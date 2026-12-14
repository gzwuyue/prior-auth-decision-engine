"""Retrieval for long documents: split into passages, embed them, and fetch the best ones for a query.

Used when a chart (hundreds of pages) or a policy (dozens of sections) is too long to put in a prompt whole.
  * chunk_chart()   splits a chart into page-aware passages and tags each with its date of service.
  * chunk_policy()  turns each policy section into one passage.
  * ChunkIndex      holds the passage vectors (cached on disk) and answers search() with cosine similarity,
                    optionally nudged toward more recent records, with at most N passages per page.
  * Embedders       SentenceTransformerEmbedder (semantic, local model) or HashingEmbedder (offline, lexical).

Needs numpy. Pages in a chart are separated by a form feed (\\f), which is how TextPdfReader writes them.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import warnings
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .models import Policy

PAGE_BREAK = "\f"
MAX_CHUNK_CHARS = 1000
DATE = re.compile(r"\b(20\d\d-\d\d-\d\d)\b")


@dataclass
class Chunk:
    id: str
    text: str
    title: str = ""
    page: int | None = None  # 1-based page of the source chart
    date: str | None = None  # ISO date of service of the page, carried forward from the previous page if absent

    @property
    def embed_text(self) -> str:
        return f"{self.title}\n{self.text}" if self.title else self.text


@dataclass
class Hit:
    chunk: Chunk
    score: float


# --------------------------------------------------------------------------- chunking

def _pack(paragraphs: list[str], limit: int) -> list[str]:
    """Greedily join paragraphs up to `limit` characters; split an oversize paragraph at sentence ends."""
    pieces: list[str] = []
    for para in paragraphs:
        if len(para) <= limit:
            pieces.append(para)
            continue
        cur = ""
        for sent in re.split(r"(?<=[.;:])\s+", para):
            if cur and len(cur) + len(sent) + 1 > limit:
                pieces.append(cur)
                cur = sent
            else:
                cur = f"{cur} {sent}".strip()
        if cur:
            pieces.append(cur)
    packed, cur = [], ""
    for piece in pieces:
        if cur and len(cur) + len(piece) + 2 > limit:
            packed.append(cur)
            cur = piece
        else:
            cur = f"{cur}\n\n{piece}".strip()
    if cur:
        packed.append(cur)
    return packed


def split_pages(note: str) -> list[str]:
    return note.split(PAGE_BREAK)


def chunk_chart(note: str, limit: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    chunks: list[Chunk] = []
    date = None
    for number, page in enumerate(split_pages(note), start=1):
        lines = [ln.rstrip() for ln in page.strip().splitlines()]
        if not any(lines):
            continue
        title = next((ln.strip() for ln in lines if ln.strip()), "")[:90]
        found = DATE.search(page)
        date = found.group(1) if found else date
        blocks = [b.strip() for b in re.split(r"\n\s*\n", "\n".join(lines)) if b.strip()]
        if len(blocks) == 1 and len(blocks[0]) > limit:  # a page with no blank lines: fall back to lines
            blocks = [ln for ln in blocks[0].splitlines() if ln.strip()]
        for n, text in enumerate(_pack(blocks, limit), start=1):
            chunks.append(Chunk(id=f"p{number}-{n}", text=text, title=title, page=number, date=date))
    return chunks


def chunk_policy(policy: Policy) -> list[Chunk]:
    return [Chunk(id=f"S{s.id}", text=s.text, title=f"{s.id} {s.title}") for s in policy.sections]


# --------------------------------------------------------------------------- embedders

class Embedder(Protocol):
    """Same shape as the embedder in the smart-provider-finder project: documents and queries are encoded
    separately because BGE / E5 models expect a different prefix on each."""

    name: str

    def encode_docs(self, texts: list[str]) -> np.ndarray: ...  # (n, dim), rows L2-normalised
    def encode_queries(self, texts: list[str]) -> np.ndarray: ...


_STOP = frozenset("a an and are as at be by for from has have in is it its of on or that the this to was were with".split())
_TOKEN = re.compile(r"[a-z0-9]+")


def _stem(tok: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(tok) > len(suffix) + 3 and tok.endswith(suffix):
            return tok[: -len(suffix)]
    return tok


class HashingEmbedder:
    """Offline stand-in: signed feature hashing of stemmed words and word pairs.

    This is lexical, not semantic: it matches shared words, not meaning ("TB test" will not find
    "QuantiFERON"). It exists so the pipeline and tests run with no download. Use SentenceTransformerEmbedder
    for real semantic retrieval.
    """

    def __init__(self, dim: int = 4096):
        self.dim = dim
        self.name = f"hashing-lexical-{dim}"

    def _vector(self, text: str) -> np.ndarray:
        toks = [_stem(t) for t in _TOKEN.findall(text.lower()) if t not in _STOP]
        feats: dict[str, int] = {}
        for feat in toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]:
            feats[feat] = feats.get(feat, 0) + 1
        v = np.zeros(self.dim, dtype=np.float32)
        for feat, count in feats.items():
            h = zlib.crc32(feat.encode())
            v[h % self.dim] += (1.0 if (h >> 16) & 1 else -1.0) * (1.0 + math.log(count))
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    def encode_docs(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._vector(t) for t in texts]) if texts else np.zeros((0, self.dim), dtype=np.float32)

    encode_queries = encode_docs


class SentenceTransformerEmbedder:
    """Semantic embeddings from a local open-source model (BGE, E5, MedCPT, PubMedBERT, MiniLM ...).

    Default BAAI/bge-small-en-v1.5 (~130 MB; set PA_EMBED_MODEL=BAAI/bge-base-en-v1.5 for the larger model the
    smart-provider-finder project uses). The model downloads from Hugging Face on first use, then is cached.
    """

    DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
    QUERY_PREFIX = {"bge": "Represent this sentence for searching relevant passages: ", "e5": "query: "}
    DOC_PREFIX = {"e5": "passage: "}

    def __init__(self, model: str | None = None):
        from sentence_transformers import SentenceTransformer  # ImportError is handled by make_embedder

        self.name = model or os.environ.get("PA_EMBED_MODEL", self.DEFAULT_MODEL)
        self._model = SentenceTransformer(self.name)
        family = "bge" if "bge" in self.name.lower() else "e5" if "e5" in self.name.lower() else None
        self._qp, self._dp = self.QUERY_PREFIX.get(family, ""), self.DOC_PREFIX.get(family, "")

    def _encode(self, texts: list[str], prefix: str) -> np.ndarray:
        if not texts:
            return np.zeros((0, self._model.get_sentence_embedding_dimension()), dtype=np.float32)
        return np.asarray(self._model.encode([prefix + t for t in texts], normalize_embeddings=True, batch_size=64,
                                             show_progress_bar=False), dtype=np.float32)

    def encode_docs(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, self._dp)

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, self._qp)


def make_embedder(kind: str | None = None) -> Embedder:
    """'st' = semantic model (fails loudly if unavailable), 'hash' = offline lexical, 'auto' (default) = semantic
    if the model loads, else a warned fallback to lexical (as in smart-provider-finder's get_embedder)."""
    kind = (kind or os.environ.get("PA_EMBEDDER", "auto")).lower()
    if kind in ("hash", "hashing", "lexical"):
        return HashingEmbedder()
    if kind not in ("auto", "st", "semantic", "sentence-transformers"):
        raise SystemExit(f"Unknown embedder '{kind}'. Use auto, st or hash.")
    try:
        return SentenceTransformerEmbedder()
    except Exception as e:
        if kind != "auto":
            raise SystemExit(f"Could not load the semantic embedding model ({e}). Install with "
                             "`pip install -r requirements-rag.txt`, or use --embedder hash for the offline fallback.") from e
        warnings.warn(f"Semantic embeddings unavailable ({type(e).__name__}); using the offline lexical embedder. "
                      "Retrieval will match shared words, not meaning.")
        return HashingEmbedder()


# --------------------------------------------------------------------------- index

class ChunkIndex:
    def __init__(self, chunks: list[Chunk], matrix: np.ndarray, embedder: Embedder):
        self.chunks, self.matrix, self.embedder = chunks, matrix, embedder
        dates = sorted({c.date for c in chunks if c.date})
        rank = {d: i / max(len(dates) - 1, 1) for i, d in enumerate(dates)}
        self._recency = np.array([rank.get(c.date, 0.0) for c in chunks], dtype=np.float32)

    @classmethod
    def build(cls, chunks: list[Chunk], embedder: Embedder, cache_dir: Path | None = None) -> "ChunkIndex":
        key = hashlib.sha1((embedder.name + "\0" + "\0".join(f"{c.id}\n{c.embed_text}" for c in chunks)).encode()).hexdigest()
        cache = Path(cache_dir) / f"{key}.npy" if cache_dir else None
        if cache and cache.exists():
            matrix = np.load(cache)
        else:
            matrix = embedder.encode_docs([c.embed_text for c in chunks])
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                np.save(cache, matrix)
        return cls(chunks, matrix, embedder)

    def search(self, query: str, k: int = 5, recency_weight: float = 0.0, max_per_page: int = 2) -> list[Hit]:
        if not self.chunks:
            return []
        sims = self.matrix @ self.embedder.encode_queries([query])[0]
        scores = sims + recency_weight * self._recency
        hits, per_page = [], {}
        for i in np.argsort(-scores):
            page = self.chunks[i].page
            if page is not None and per_page.get(page, 0) >= max_per_page:
                continue
            per_page[page] = per_page.get(page, 0) + 1
            hits.append(Hit(self.chunks[i], float(sims[i])))
            if len(hits) == k:
                break
        return hits
