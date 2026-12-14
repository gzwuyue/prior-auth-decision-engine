"""Local web front end for the prior-authorization decision engine.

    pip install -r requirements-web.txt
    python -m webapp.app            # then open http://127.0.0.1:5050

Runs only on your own machine (binds to 127.0.0.1). The keyword extractor is fully offline;
Claude mode needs ANTHROPIC_API_KEY, from the environment or from the project's .env file.
Audit records go to ./audit (override with PA_AUDIT_DIR), exactly like the CLI.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import shutil
import sys
import tempfile
import time
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_dotenv(path: Path) -> None:
    """Tiny .env reader (KEY=value lines). Real environment variables win; placeholders are ignored."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and "your-key-here" not in value and key not in os.environ:
            os.environ[key] = value


load_dotenv(ROOT / ".env")  # must run before pa_engine is imported: PA_MODEL is read at import time

from flask import Flask, abort, jsonify, request, send_file, send_from_directory  # noqa: E402

from pa_engine import ClaudeDocumentReader, ClaudeExtractor, KeywordExtractor, PriorAuthEngine, TesseractReader  # noqa: E402
from pa_engine import load_policies, load_public_notes, load_requests  # noqa: E402
from pa_engine.data import DATA_DIR, cpt_index  # noqa: E402
from pa_engine.extractors import DEFAULT_MODEL  # noqa: E402
from pa_engine import logic  # noqa: E402
from pa_engine.intake import AutoReader, ManualIntakeRequired, TextPdfReader, route  # noqa: E402
from pa_engine.models import PARequest  # noqa: E402

STATIC_DIR = Path(__file__).resolve().parent / "static"
SCAN_DIR = DATA_DIR / "scans"
LONG_DIR = DATA_DIR / "long_cases"  # extra long-form examples (kept out of the eval set and the scans folder)
AUDIT_DIR = Path(os.environ.get("PA_AUDIT_DIR") or ROOT / "audit")
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
MAX_NOTE_CHARS = 50_000

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024  # uploaded fax PDFs
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0


# --------------------------------------------------------------------------- plumbing

class UserError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def api(fn):
    """Turn exceptions (including the engine's SystemExit hints) into JSON errors for the UI."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except UserError as e:
            return jsonify(error=e.message), e.status
        except SystemExit as e:  # ClaudeExtractor / TesseractReader report setup problems this way
            msg = str(e.code) if e.code else "Request failed."
            msg = msg.replace("Or run with --offline to use the keyword baseline.", "Or switch to the Keyword extractor.")
            msg = msg.replace(", or use --ocr claude.", ", or switch the fax reader to Claude vision.")
            return jsonify(error=msg), 400
        except Exception as e:  # noqa: BLE001
            app.logger.exception("request failed")
            return jsonify(error=f"{type(e).__name__}: {e}"), 500

    return wrapper


@app.before_request
def local_only():
    """Only answer requests addressed to localhost, and refuse cross-site POSTs (DNS-rebinding / CSRF)."""
    if request.host.rsplit(":", 1)[0].strip("[]").lower() not in ("127.0.0.1", "localhost", "::1"):
        abort(403)
    origin = request.headers.get("Origin")
    if origin and request.method not in ("GET", "HEAD") and urlparse(origin).netloc != request.host:
        abort(403)


def claude_ready() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY")) and find_spec("anthropic") is not None


_tesseract: bool | None = None


def tesseract_ready() -> bool:
    global _tesseract
    if _tesseract is None:
        try:
            import pymupdf  # noqa: F401
            import pytesseract

            pytesseract.get_tesseract_version()
            _tesseract = True
        except Exception:  # noqa: BLE001
            _tesseract = False
    return _tesseract


def stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def all_requests() -> dict[str, PARequest]:
    extra = load_requests(LONG_DIR / "requests.jsonl") if (LONG_DIR / "requests.jsonl").exists() else []
    return {r.request_id: r for r in load_requests() + load_public_notes() + extra}


def find_scan(request_id: str) -> Path | None:
    if not ID_RE.match(request_id):
        return None
    for folder in (SCAN_DIR, LONG_DIR):
        path = folder / f"{request_id}.pdf"
        if path.is_file():
            return path
    return None


_embedder = None


def rag_ready() -> bool:
    return find_spec("numpy") is not None


def semantic_ready() -> bool:
    return rag_ready() and find_spec("sentence_transformers") is not None


def get_embedder():
    """One embedder per process: loading a semantic model takes seconds, so do it once."""
    global _embedder
    if _embedder is None:
        from pa_engine.retrieval import make_embedder

        _embedder = make_embedder()  # semantic if installed and loadable, else the offline lexical fallback (warns)
    return _embedder


def make_extractor(kind: str):
    if kind == "keyword":
        return KeywordExtractor()
    if kind == "claude":
        return ClaudeExtractor()  # SystemExit with a helpful hint if the key/SDK is missing
    if kind in ("rag-keyword", "rag-claude"):
        if not rag_ready():
            raise UserError("Retrieval needs numpy: pip install -r requirements-rag.txt")
        from pa_engine.rag import RAGExtractor

        return RAGExtractor(judge=kind.split("-", 1)[1], embedder=get_embedder(), cache_dir=ROOT / ".rag_cache")
    raise UserError("Unknown extractor.")


def make_reader(kind: str):
    if kind == "claude":
        return ClaudeDocumentReader()
    if kind == "tesseract":
        return TesseractReader()
    if kind == "text":
        return TextPdfReader()
    if kind == "auto":  # text-layer PDFs are read directly; scans go to Claude vision
        return AutoReader(lambda: ClaudeDocumentReader())
    raise UserError("Unknown fax reader.")


def policy_meta(p) -> dict:
    texts = {c.id: c.text for c in p.all_criteria}
    return {
        "policy_id": p.policy_id, "service": p.service, "logic": p.logic, "cpt_codes": p.cpt_codes,
        "required": [{"id": c.id, "text": c.text} for c in p.required],
        "override_any": [{"id": c.id, "text": c.text} for c in p.override_any],
        "tree": logic.evaluate(p.tree, {}, texts) if p.tree else None,  # the rule structure, nothing evaluated yet
        "n_sections": len(p.sections),
    }


def build_view(det: dict, req: dict, policy, gold: dict | None, transcript: dict | None = None,
               elapsed_ms: int | None = None, reviewed_at: str | None = None) -> dict:
    """Shape one review for the UI: determination + criterion text + gold comparison + intake info."""
    kind = "criterion" if policy.tree else "required"
    meta = {c.id: (c.text, kind) for c in policy.required} | {c.id: (c.text, "override") for c in policy.override_any}
    gold_crit = (gold or {}).get("criteria", {})
    gold_pages = {k: sorted({e["page"] for e in v}) for k, v in (gold or {}).get("evidence", {}).items()}
    for a in det["assessments"]:
        a["gold_pages"] = gold_pages.get(a["criterion_id"], [])
        a["text"], a["kind"] = meta.get(a["criterion_id"], ("", "required"))
        g = gold_crit.get(a["criterion_id"])
        a["gold"], a["gold_match"] = g, (None if g is None else g == a["status"])
    gold_view = None
    if gold and gold.get("decision"):
        gold_view = {"decision": gold["decision"], "match": gold["decision"] == det["decision"],
                     "unsafe_approval": det["decision"] == "APPROVE" and gold["decision"] != "APPROVE"}
    return {"request": req, "policy": policy_meta(policy), "determination": det, "gold": gold_view,
            "transcript": transcript, "elapsed_ms": elapsed_ms, "reviewed_at": reviewed_at}


def request_dict(r: PARequest) -> dict:
    return {"request_id": r.request_id, "policy_id": r.policy_id, "member_id": r.member_id,
            "provider": r.provider, "clinical_note": r.clinical_note}


# --------------------------------------------------------------------------- routes

@app.get("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.get("/api/status")
@api
def status():
    return jsonify(claude=claude_ready(), tesseract=tesseract_ready(), model=DEFAULT_MODEL,
                   rag=rag_ready(), semantic=semantic_ready(), audit_dir=str(AUDIT_DIR))


@app.get("/api/policies")
@api
def policies():
    return jsonify([policy_meta(p) for p in load_policies().values()])


@app.get("/api/samples")
@api
def samples():
    out = []
    for r in all_requests().values():
        src = r.source or {}
        out.append({**request_dict(r), "gold_decision": (r.gold or {}).get("decision"),
                    "has_scan": find_scan(r.request_id) is not None,
                    "real_note": bool(src), "source_name": src.get("sample_name", "")})
    return jsonify(out)


@app.get("/api/scan/<scan_id>.pdf")
def scan_pdf(scan_id: str):
    path = find_scan(scan_id)
    if path is None:
        abort(404)
    return send_file(path, mimetype="application/pdf")


@app.post("/api/review")
@api
def review():
    body = request.get_json(silent=True) or {}
    policies_ = load_policies()
    if body.get("request_id"):
        req = all_requests().get(str(body["request_id"]))
        if req is None:
            raise UserError("Unknown request id.", 404)
    else:
        pid = body.get("policy_id")
        note = str(body.get("clinical_note") or "").strip()
        if pid not in policies_:
            raise UserError("Choose a coverage policy.")
        if not note:
            raise UserError("Paste a clinical note to review.")
        if len(note) > MAX_NOTE_CHARS:
            raise UserError("That note is too long (limit 50,000 characters).")
        req = PARequest(request_id=f"CUSTOM-{stamp()}", policy_id=pid,
                        member_id=str(body.get("member_id") or "")[:40],
                        provider=str(body.get("provider") or "")[:120], clinical_note=note)
    engine = PriorAuthEngine(policies_, make_extractor(str(body.get("extractor") or "keyword")), audit_dir=AUDIT_DIR)
    t0 = time.perf_counter()
    det = engine.review(req)
    return jsonify(build_view(det.to_dict(), request_dict(req), policies_[req.policy_id], req.gold,
                              elapsed_ms=round((time.perf_counter() - t0) * 1000)))


@app.post("/api/review-scan")
@api
def review_scan():
    form, policies_ = request.form, load_policies()
    known = all_requests()
    tmp_dir = None
    try:
        upload = request.files.get("file")
        if upload and upload.filename:
            data = upload.read()
            if not data.startswith(b"%PDF"):
                raise UserError("That file doesn't look like a PDF.")
            stem = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(upload.filename).stem)[:40].strip("-") or "scan"
            rid = f"UPLOAD-{stamp()}-{stem}"
            tmp_dir = Path(tempfile.mkdtemp(prefix="pa_upload_"))
            path = tmp_dir / f"{rid}.pdf"
            path.write_bytes(data)
            display_name, gold = Path(upload.filename).name, None
        elif form.get("scan_id"):
            rid = form["scan_id"]
            path = find_scan(rid)
            if path is None:
                raise UserError("Unknown sample scan.", 404)
            display_name = path.name
            gold = known[rid].gold if rid in known else None
        else:
            raise UserError("Choose a fax PDF to read.")

        reader = make_reader(form.get("ocr", "auto"))
        extractor = make_extractor(form.get("extractor", "keyword"))
        t0 = time.perf_counter()
        transcript = reader.transcribe(path)
        transcript.source_file = display_name
        try:
            req = route(transcript, policies_, cpt_index(policies_), request_id=rid)
        except ManualIntakeRequired as e:
            return jsonify(manual_intake=True, reason=str(e), transcript=transcript.to_dict(),
                           elapsed_ms=round((time.perf_counter() - t0) * 1000))
        engine = PriorAuthEngine(policies_, extractor, audit_dir=AUDIT_DIR)
        det = engine.review(req, transcript=transcript)
        return jsonify(build_view(det.to_dict(), request_dict(req), policies_[req.policy_id], gold,
                                  transcript.to_dict(), round((time.perf_counter() - t0) * 1000)))
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


@app.get("/api/audit")
@api
def audit_list():
    items = []
    if AUDIT_DIR.is_dir():
        for p in sorted(AUDIT_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:200]:
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            items.append({"request_id": rec.get("request_id", p.stem), "policy_id": rec.get("policy_id"),
                          "decision": rec.get("decision"), "extractor": rec.get("extractor"),
                          "model": rec.get("model"), "reviewed_at": rec.get("reviewed_at"),
                          "scan": "intake" in rec})
    return jsonify(items)


@app.get("/api/audit/<rid>")
@api
def audit_get(rid: str):
    path = AUDIT_DIR / f"{rid}.json"
    if not ID_RE.match(rid) or not path.is_file():
        raise UserError("No audit record with that id.", 404)
    rec = json.loads(path.read_text(encoding="utf-8"))
    policies_ = load_policies()
    policy = policies_.get(rec.get("policy_id"))
    if policy is None:
        raise UserError("The policy for this record no longer exists.", 404)
    known = all_requests().get(rid)
    intake = rec.get("intake")
    note = known.clinical_note if known else (intake or {}).get("clinical_note", "")
    req = {"request_id": rid, "policy_id": policy.policy_id,
           "member_id": known.member_id if known else (intake or {}).get("member_id", ""),
           "provider": known.provider if known else (intake or {}).get("provider", ""), "clinical_note": note}
    det = {k: rec.get(k) for k in ("request_id", "policy_id", "decision", "reasons", "assessments", "extractor", "model")}
    return jsonify(build_view(det, req, policy, known.gold if known else None, intake,
                              reviewed_at=rec.get("reviewed_at")))


def main() -> None:
    ap = argparse.ArgumentParser(description="Local web UI for the prior-authorization decision engine")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5050)))
    ap.add_argument("--open", action="store_true", help="open the app in your default browser")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    print(f"Prior-auth web app running at {url}   (Ctrl+C to stop)")
    print(f"  Claude mode: {'ready' if claude_ready() else 'no ANTHROPIC_API_KEY found - keyword mode only'}")
    if args.open:
        import threading
        import webbrowser

        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
