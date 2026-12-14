"""Evaluate retrieval and RAG extraction on the long cases (PA-5001, the 152-page chart).

    python -m eval.run_rag_eval                       # offline: lexical embedder, keyword judge
    python -m eval.run_rag_eval --embedder st         # semantic embeddings (downloads the model once)
    python -m eval.run_rag_eval --embedder st --claude   # adds Claude: plain (whole chart) vs RAG (retrieved passages)

Metrics
  recall@k          share of criteria whose retrieved passages include at least one gold evidence page
  criterion_acc     criterion calls matching the gold labels (19 criteria)
  decision          final decision, against the gold decision
  prompt_chars      characters of chart/policy text sent to the model (RAG sends a fraction)
Gold evidence pages are written by data/make_chart_150.py next to each criterion label.
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

from pa_engine import ClaudeExtractor, KeywordExtractor, PriorAuthEngine, load_policies, load_requests
from pa_engine.data import DATA_DIR
from pa_engine.rag import RAGExtractor
from pa_engine.retrieval import make_embedder

OUT_DIR = Path(__file__).resolve().parent / "results"


def score(det, request) -> dict:
    gold = request.gold["criteria"]
    wrong = [a.criterion_id for a in det.assessments if a.status.value != gold[a.criterion_id]]
    return {"extractor": det.extractor, "decision": det.decision.value, "gold_decision": request.gold["decision"],
            "criterion_correct": len(gold) - len(wrong), "criterion_total": len(gold), "wrong": wrong,
            "unsafe_approval": det.decision.value == "APPROVE" and request.gold["decision"] != "APPROVE",
            "ungrounded": sum(not a.grounded for a in det.assessments)}


def recall_at_k(retrieval: dict, request) -> dict:
    ev, hit, misses = request.gold["evidence"], 0, {}
    for cid, items in ev.items():
        got = {p["page"] for p in retrieval["criteria"][cid]["passages"]}
        if any(i["page"] in got for i in items):
            hit += 1
        else:
            misses[cid] = {"gold_pages": sorted({i["page"] for i in items}), "retrieved_pages": sorted(got)}
    return {"hit": hit, "total": len(ev), "misses": misses}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedder", choices=["auto", "st", "hash"], default="hash")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--claude", action="store_true", help="also run Claude (needs ANTHROPIC_API_KEY): whole chart vs RAG")
    args = ap.parse_args()
    warnings.simplefilter("ignore")

    requests = [r for r in load_requests(DATA_DIR / "long_cases" / "requests.jsonl") if r.gold and "evidence" in r.gold]
    policies = load_policies()
    embedder = make_embedder(args.embedder)
    runs = [("keyword (whole chart)", KeywordExtractor()),
            ("rag + keyword judge", RAGExtractor("keyword", embedder, top_k=args.top_k, cache_dir=Path(".rag_cache")))]
    if args.claude:
        runs += [("claude (whole chart)", ClaudeExtractor()),
                 ("rag + claude judge", RAGExtractor("claude", embedder, top_k=args.top_k, cache_dir=Path(".rag_cache")))]

    results = []
    for req in requests:
        for label, ex in runs:
            det = PriorAuthEngine(policies, ex).review(req)
            row = score(det, req) | {"label": label, "request_id": req.request_id}
            if getattr(ex, "last_retrieval", None):
                row["retrieval"] = recall_at_k(ex.last_retrieval, req)
                row["prompt_chars"] = ex.last_retrieval["prompt_chars"]
            else:
                row["prompt_chars"] = len(req.clinical_note) if label.startswith("claude") else None
            results.append(row)

    lines = [f"# RAG eval on long cases (embedder: {embedder.name}, top_k={args.top_k})", "",
             "| Request | Extractor | Decision (gold) | Criteria correct | Recall@k | Prompt chars |", "| --- | --- | --- | --- | --- | --- |"]
    for r in results:
        rec = f"{r['retrieval']['hit']}/{r['retrieval']['total']}" if "retrieval" in r else "-"
        lines.append(f"| {r['request_id']} | {r['label']} | {r['decision']} ({r['gold_decision']}) | "
                     f"{r['criterion_correct']}/{r['criterion_total']} | {rec} | {r['prompt_chars'] or '-'} |")
    md = "\n".join(lines) + "\n"
    OUT_DIR.mkdir(exist_ok=True)
    stem = f"rag__{embedder.name.replace('/', '_')}{'__claude' if args.claude else ''}"
    (OUT_DIR / f"{stem}.json").write_text(json.dumps(results, indent=2))
    (OUT_DIR / f"{stem}.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
