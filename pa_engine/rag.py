"""Retrieval-augmented extractors for long charts and long policies.

Instead of putting a 150-page chart and a 30-section policy into one prompt, the extractor
  1. splits the chart into page-aware passages and the policy into sections,
  2. embeds them and retrieves, per criterion, the best chart passages and policy sections,
  3. lets a judge assess each criterion from only those passages:
       judge="claude"   one Claude call over the retrieved passages (structured outputs)
       judge="keyword"  the regex baseline, applied to the retrieved passages newest-first (offline)
  4. runs the same verbatim-quote guardrail against the FULL chart, so a quote that is not really in
     the record is downgraded to NOT_DOCUMENTED no matter what retrieval returned.
It records which passages were retrieved for each criterion (`last_retrieval`) for the audit trail.
"""
from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path

from .extractors import (ASSESSMENT_SCHEMA, DEFAULT_MODEL, SYSTEM_PROMPT, ClaudeExtractor, KeywordExtractor,
                         _normalize, ground)
from .models import Assessment, Criterion, PARequest, Policy, Status
from .retrieval import Chunk, ChunkIndex, Hit, chunk_chart, chunk_policy, make_embedder, split_pages

RAG_SYSTEM_PROMPT = SYSTEM_PROMPT + """
You are NOT shown the whole chart. For each criterion you get the passages that a search returned,
each labelled with its page and date of service, plus the policy sections that apply.
  - Records accumulate over years and disagree. When passages conflict, the later date of service prevails.
  - A value recorded while a drug was controlling the disease (for example a low BSA on treatment) is not the
    pre-treatment severity; read the policy section for what counts.
  - If the passages do not establish the criterion, answer NOT_DOCUMENTED. Do not guess from what a chart
    like this usually contains."""


class RAGExtractor:
    def __init__(self, judge: str = "claude", embedder=None, top_k: int = 5, policy_k: int = 2,
                 recency_weight: float = 0.05, cache_dir: Path | None = None, client=None, model: str = DEFAULT_MODEL):
        if judge not in ("claude", "keyword"):
            raise ValueError("judge must be 'claude' or 'keyword'")
        self.judge, self.top_k, self.policy_k, self.recency_weight = judge, top_k, policy_k, recency_weight
        self.embedder = embedder or make_embedder()
        self.cache_dir = cache_dir
        self.name = f"rag-{judge}"
        self.model = model if judge == "claude" else None
        self._claude = ClaudeExtractor(client=client, model=model) if judge == "claude" else None
        self._keyword = KeywordExtractor()
        self._local = threading.local()  # the web app is threaded; keep each request's retrieval record separate
        self._indexes: dict[str, ChunkIndex] = {}

    @property
    def last_retrieval(self) -> dict | None:
        return getattr(self._local, "retrieval", None)

    # ------------------------------------------------------------------ indexes

    def _index(self, key: str, chunks: list[Chunk]) -> ChunkIndex:
        key = hashlib.sha1(f"{self.embedder.name}|{key}".encode()).hexdigest()
        if key not in self._indexes:
            if len(self._indexes) >= 8:
                self._indexes.pop(next(iter(self._indexes)))
            self._indexes[key] = ChunkIndex.build(chunks, self.embedder, self.cache_dir)
        return self._indexes[key]

    # ------------------------------------------------------------------ main entry

    def assess(self, request: PARequest, policy: Policy) -> list[Assessment]:
        note = request.clinical_note
        chart = self._index(note, chunk_chart(note))
        sections = self._index(f"{policy.policy_id}:{len(policy.sections)}", chunk_policy(policy)) if policy.sections else None

        queries = {c.id: f"{c.text} {c.query}".strip() for c in policy.all_criteria}
        chart_hits = {cid: chart.search(q, self.top_k, self.recency_weight) for cid, q in queries.items()}
        policy_hits = {cid: sections.search(q, self.policy_k) if sections else [] for cid, q in queries.items()}

        if self.judge == "claude":
            results, prompt_chars = self._judge_claude(request, policy, chart_hits, policy_hits)
        else:
            results, prompt_chars = self._judge_keyword(policy, chart_hits), 0
        pages = split_pages(note)
        results = [ground(a, note) for a in results]  # the quote must exist in the FULL chart, not just the passages
        for a in results:
            a.retrieved = [h.chunk.id for h in chart_hits[a.criterion_id]]
            a.page = self._locate(a, chart_hits[a.criterion_id], pages)

        self._local.retrieval = {
            "embedder": self.embedder.name, "judge": self.judge, "top_k": self.top_k,
            "chart_pages": len(pages), "chart_chars": len(note), "chart_passages": len(chart.chunks),
            "policy_sections": len(policy.sections), "prompt_chars": prompt_chars,
            "criteria": {cid: {"query": queries[cid],
                               "passages": [{"id": h.chunk.id, "page": h.chunk.page, "date": h.chunk.date,
                                             "score": round(h.score, 3)} for h in chart_hits[cid]],
                               "policy": [{"id": h.chunk.id, "title": h.chunk.title, "score": round(h.score, 3)}
                                          for h in policy_hits[cid]]}
                         for cid in queries},
        }
        return results

    # ------------------------------------------------------------------ judges

    def _judge_keyword(self, policy: Policy, chart_hits: dict[str, list[Hit]]) -> list[Assessment]:
        out = []
        for c in policy.all_criteria:
            newest_first = sorted(chart_hits[c.id], key=lambda h: (h.chunk.date or "", h.chunk.page or 0), reverse=True)
            found = Assessment(c.id, Status.NOT_DOCUMENTED, "", "No pattern matched in the retrieved passages.")
            for h in newest_first:
                a = self._keyword._assess_one(c, h.chunk.text)
                if a.status != Status.NOT_DOCUMENTED:
                    found = a
                    break
            out.append(found)
        return out

    def _prompt(self, policy: Policy, chart_hits, policy_hits) -> str:
        passages: dict[str, Hit] = {h.chunk.id: h for hs in chart_hits.values() for h in hs}
        sections: dict[str, Hit] = {h.chunk.id: h for hs in policy_hits.values() for h in hs}
        parts = [f"Service requested: {policy.service}\n"]
        if sections:
            parts.append("Policy sections that apply (excerpts of the full policy):")
            parts += [f'<policy_section id="{i}" title="{h.chunk.title}">\n{h.chunk.text}\n</policy_section>'
                      for i, h in sorted(sections.items())]
        parts.append("\nPassages retrieved from the patient's chart:")
        for i, h in sorted(passages.items(), key=lambda kv: (kv[1].chunk.page or 0, kv[0])):
            c = h.chunk
            parts.append(f'<passage id="{i}" page="{c.page}" date="{c.date or "unknown"}" title="{c.title}">\n{c.text}\n</passage>')
        parts.append("\nCoverage criteria (with the passages and policy sections searched for each):")
        for c in policy.all_criteria:
            p = ", ".join(h.chunk.id for h in chart_hits[c.id])
            s = ", ".join(h.chunk.id for h in policy_hits[c.id])
            parts.append(f"- {c.id}: {c.text}  [passages: {p}]" + (f" [policy: {s}]" if s else ""))
        parts.append("\nAssess every criterion listed above. evidence_quote must be copied verbatim from a passage.")
        return "\n".join(parts)

    def _judge_claude(self, request, policy, chart_hits, policy_hits):
        prompt = self._prompt(policy, chart_hits, policy_hits)
        response = self._claude._call(
            model=self.model, max_tokens=8000, system=RAG_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_config={"format": {"type": "json_schema", "schema": ASSESSMENT_SCHEMA}},
        )
        if getattr(response, "stop_reason", None) in ("refusal", "max_tokens"):
            raise RuntimeError(f"{request.request_id}: model stopped early ({response.stop_reason}).")
        text = next(b.text for b in response.content if getattr(b, "type", None) == "text")
        by_id = {a["criterion_id"]: a for a in json.loads(text).get("assessments", [])}
        out = []
        for c in policy.all_criteria:
            a = by_id.get(c.id)
            if a is None:
                out.append(Assessment(c.id, Status.NOT_DOCUMENTED, "", "Model returned no assessment."))
            else:
                out.append(Assessment(c.id, Status(a["status"]), a.get("evidence_quote", ""), a.get("rationale", "")))
        return out, len(prompt)

    # ------------------------------------------------------------------ guardrail + page lookup

    def _locate(self, a: Assessment, hits: list[Hit], pages: list[str]) -> int | None:
        quote = _normalize(a.evidence_quote)
        if not quote or a.status == Status.NOT_DOCUMENTED:
            return None
        retrieved = [h.chunk for h in hits if quote in _normalize(h.chunk.text)]
        if retrieved:  # a quote can repeat across pages (copy-forward); prefer the newest retrieved copy
            return max(retrieved, key=lambda c: (c.date or "", c.page or 0)).page
        return next((n for n, p in enumerate(pages, start=1) if quote in _normalize(p)), None)
