"""Retrieval, the RAG extractor and the text-PDF reader. No API key, no model download: the embedder is the
offline lexical one and the Claude client is mocked."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")

from pa_engine import PriorAuthEngine, load_policies, load_requests  # noqa: E402
from pa_engine.data import DATA_DIR  # noqa: E402
from pa_engine.models import Status  # noqa: E402
from pa_engine.rag import RAGExtractor  # noqa: E402
from pa_engine.retrieval import ChunkIndex, HashingEmbedder, chunk_chart, chunk_policy, make_embedder  # noqa: E402

LONG = DATA_DIR / "long_cases"
POLICY = load_policies()["BIO-PSO-01"]
CHART = {r.request_id: r for r in load_requests(LONG / "requests.jsonl")}.get("PA-5001")
needs_chart = pytest.mark.skipif(CHART is None, reason="run data/make_chart_150.py first")


def test_chunk_chart_keeps_pages_and_carries_dates_forward():
    note = "NOTE A\nDate of service: 2020-01-02\n\nfirst page text\f\nNOTE B\nno date on this page\f\nNOTE C\nDate of service: 2021-05-06\nlast"
    chunks = chunk_chart(note)
    assert [c.page for c in chunks] == [1, 2, 3]
    assert [c.date for c in chunks] == ["2020-01-02", "2020-01-02", "2021-05-06"]
    assert chunks[1].title == "NOTE B"


def test_long_pages_split_but_never_cross_a_page():
    page = "\n\n".join(f"Paragraph {i}. " + "word " * 80 for i in range(10))
    chunks = chunk_chart(page + "\f" + page)
    assert len(chunks) > 4 and all(len(c.text) <= 1100 for c in chunks)
    assert {c.page for c in chunks} == {1, 2}


def test_policy_retrieval_finds_the_right_section():
    idx = ChunkIndex.build(chunk_policy(POLICY), HashingEmbedder())
    assert idx.search("methotrexate weekly dose intolerance liver enzymes", 1)[0].chunk.id == "S3.4.3"
    assert idx.search("phototherapy narrowband UVB sessions", 1)[0].chunk.id == "S3.4.2"


def test_recency_weight_prefers_the_newer_record():
    note = "Date of service: 2019-01-01\nBSA 18 percent psoriasis\f\nDate of service: 2026-03-04\nBSA 14 percent psoriasis"
    idx = ChunkIndex.build(chunk_chart(note), HashingEmbedder())
    assert idx.search("BSA percent psoriasis", 1, recency_weight=0.0)[0].chunk.page in (1, 2)
    assert idx.search("BSA percent psoriasis", 1, recency_weight=0.5)[0].chunk.page == 2


def test_max_per_page_diversifies():
    note = "\n\n".join(f"block {i} psoriasis plaque " + "x" * 900 for i in range(6)) + "\fother page psoriasis plaque"
    hits = ChunkIndex.build(chunk_chart(note), HashingEmbedder()).search("psoriasis plaque", 4, max_per_page=2)
    pages = [h.chunk.page for h in hits]
    assert pages.count(1) <= 2 and 2 in pages


def test_index_cache_round_trip(tmp_path):
    chunks = chunk_policy(POLICY)
    a = ChunkIndex.build(chunks, HashingEmbedder(), tmp_path)
    assert len(list(tmp_path.glob("*.npy"))) == 1
    b = ChunkIndex.build(chunks, HashingEmbedder(), tmp_path)  # loaded, not recomputed
    assert np.allclose(a.matrix, b.matrix)


def test_embedder_factory_hash_and_error():
    assert make_embedder("hash").name.startswith("hashing")
    with pytest.raises(SystemExit):
        make_embedder("nope")


# ---------------------------------------------------------------- the text-layer PDF and the 152-page chart

@needs_chart
def test_text_pdf_reader_reads_the_chart_without_ocr():
    pytest.importorskip("pymupdf")
    from pa_engine.intake import TextPdfReader, route
    from pa_engine import cpt_index

    t = TextPdfReader().transcribe(LONG / "PA-5001.pdf")
    assert t.page_count >= 150 and t.reader == "text-pdf"
    assert (t.member_id, t.cpt_code, t.provider) == ("M-72618", "J3590", "Lakeshore Dermatology Associates")
    assert t.clinical_note == CHART.clinical_note  # the stored record is exactly what the reader returns
    assert "SYNTHETIC EMR EXPORT" not in t.clinical_note and "Page 12 of" not in t.clinical_note  # running header/footer stripped
    assert "Date of service: 2026-03-04" in t.clinical_note  # real content that repeats on many pages is kept
    policies = load_policies()
    assert route(t, policies, cpt_index(policies), "PA-5001").policy_id == "BIO-PSO-01"


@needs_chart
def test_auto_reader_uses_text_layer_and_builds_the_scan_reader_only_when_needed():
    pytest.importorskip("pymupdf")
    from pa_engine.intake import AutoReader

    def boom():
        raise AssertionError("scan reader must not be built for a text PDF")

    assert AutoReader(boom).transcribe(LONG / "PA-5001.pdf").reader == "text-pdf"
    scan = DATA_DIR / "scans" / "PA-1001.pdf"
    if scan.exists():
        got = []
        fake = SimpleNamespace(transcribe=lambda p: got.append(p) or "scan-result")
        assert AutoReader(lambda: fake).transcribe(scan) == "scan-result" and got


@needs_chart
def test_chart_has_the_decoys_it_claims_to():
    note = CHART.clinical_note
    assert len(note.split("\f")) >= 150
    for decoy in ("INDETERMINATE", "300 mg subcutaneous every 4 weeks", "BSA 4%", "adalimumab", "bronchitis", "Methotrexate 7.5 mg once weekly".lower()):
        assert decoy.lower() in note.lower(), decoy
    gold = CHART.gold
    assert gold["decision"] == "APPROVE" and len(gold["criteria"]) == 19
    for cid, items in gold["evidence"].items():
        pages = note.split("\f")
        for it in items:
            assert " ".join(it["quote"].split()) in " ".join(pages[it["page"] - 1].split()), (cid, it)


@needs_chart
def test_rag_keyword_extractor_finds_pages_and_records_retrieval():
    det = PriorAuthEngine(load_policies(), RAGExtractor("keyword", HashingEmbedder())).review(CHART)
    by = {a.criterion_id: a for a in det.assessments}
    assert by["TB_SCREEN"].status == Status.MET and by["TB_SCREEN"].page == 139  # newest record wins over the 2023/2025 tests
    r = det.retrieval
    assert r["chart_pages"] >= 150 and set(r["criteria"]) == {c.id for c in POLICY.all_criteria}
    assert det.trace["op"] == "all" and det.trace["result"] in {"MET", "NOT_MET", "NOT_DOCUMENTED"}


def _fake_claude(answers: dict, seen: list):
    def create(**kw):
        seen.append(kw)
        items = [{"criterion_id": c, "status": s, "evidence_quote": q, "rationale": "test"} for c, (s, q) in answers.items()]
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps({"assessments": items}))])
    return SimpleNamespace(messages=SimpleNamespace(create=create))


@needs_chart
def test_rag_claude_extractor_sends_only_retrieved_passages_and_still_grounds_quotes():
    answers = {c: (CHART.gold["criteria"][c], items[-1]["quote"]) for c, items in CHART.gold["evidence"].items()}
    answers["TB_SCREEN"] = ("MET", "QuantiFERON was clearly negative in every test")  # invented: must be downgraded
    seen: list = []
    ex = RAGExtractor("claude", HashingEmbedder(), client=_fake_claude(answers, seen))
    det = PriorAuthEngine(load_policies(), ex).review(CHART)
    prompt = seen[0]["messages"][0]["content"]
    assert 'page="139"' not in prompt or "<passage" in prompt
    assert len(prompt) < 0.6 * len(CHART.clinical_note)  # a fraction of the chart, not the chart
    assert "<policy_section" in prompt and "Passages retrieved" in prompt
    by = {a.criterion_id: a for a in det.assessments}
    assert by["TB_SCREEN"].status == Status.NOT_DOCUMENTED and not by["TB_SCREEN"].grounded
    assert by["TB_SCREEN"].page is None
    assert by["DX_CONFIRMED"].status == Status.MET and by["DX_CONFIRMED"].page in (9, 138)
    assert det.retrieval["prompt_chars"] == len(prompt)
    assert det.decision.value == "REQUEST_INFO"  # the downgraded TB screen asks for documentation instead of approving


def test_rag_extractor_rejects_unknown_judge():
    with pytest.raises(ValueError):
        RAGExtractor("magic", HashingEmbedder())
