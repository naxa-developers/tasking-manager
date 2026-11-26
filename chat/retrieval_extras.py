"""Retrieval refinements around the hybrid (dense + BM25) search.

- TM vocabulary expansion for the keyword arm: users say "checkout", "reject",
  "square"; the docs say "lock", "invalidate", "task".
- Optional cross-encoder reranking of the fused candidates (a llama.cpp
  server started with --reranking, or any /v1/rerank-compatible endpoint).
- Small-to-big: the chunk right after the best passage, when a procedure
  continues across a heading boundary.
"""

from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from loguru import logger

from chat.env import env_float, env_int

# Phrase users type -> words the knowledge base uses. Expansion only adds
# terms to the BM25 query; the dense query is left as the user wrote it.
TM_SYNONYMS: Dict[str, str] = {
    "check out": "lock",
    "checkout": "lock",
    "reserve": "lock",
    "claim": "lock",
    "release": "unlock stop mapping",
    "give back": "unlock stop mapping",
    "reject": "invalidate",
    "send back": "invalidate",
    "sent back": "invalidated",
    "approve": "validate",
    "accept": "validate",
    "review": "validate",
    "submit": "mark mapped",
    "finish": "mark mapped",
    "done mapping": "mark mapped",
    "square": "task",
    "grid cell": "task",
    "tile": "task",
    "aoi": "area of interest",
    "area of interest": "aoi",
    "id editor": "iD",
    "rapid": "Rapid editor",
    "potlatch": "editor",
    "cloudy": "bad imagery",
    "blurry": "bad imagery",
    "imagery offset": "imagery alignment",
    "level up": "mapping level badges",
    "rank": "mapping level",
    "pm": "project manager",
    "admin": "administrator",
    "org": "organisation",
    "organization": "organisation",
    "hashtag": "changeset comment",
}

_SYNONYM_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(rf"\b{re.escape(phrase)}\b", re.I), expansion)
    for phrase, expansion in sorted(TM_SYNONYMS.items(), key=lambda kv: -len(kv[0]))
]


def expand_keywords(question: str) -> str:
    """The BM25 query: the question plus the TM words for what it describes."""
    extra = [
        expansion
        for pattern, expansion in _SYNONYM_PATTERNS
        if pattern.search(question)
    ]
    if not extra:
        return question
    return question + " " + " ".join(dict.fromkeys(extra))


def neighbour_key(metadata: Dict[str, Any]) -> Optional[Tuple[str, int]]:
    doc_id = metadata.get("doc_id")
    index = metadata.get("chunk_index")
    if not doc_id or not isinstance(index, int):
        return None
    return str(doc_id), index


def neighbour_enabled() -> bool:
    return (os.getenv("RAG_NEIGHBOUR_EXPANSION") or "1").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


# Reranking -------------------------------------------------------------------


def rerank_config() -> Optional[Dict[str, Any]]:
    """None unless RAG_RERANK_API_BASE is set (reranking is opt-in)."""
    base = (os.getenv("RAG_RERANK_API_BASE") or "").strip().rstrip("/")
    if not base:
        return None
    return {
        "url": base if base.endswith("/rerank") else f"{base}/rerank",
        "model": (os.getenv("RAG_RERANK_MODEL") or "reranker").strip(),
        "candidates": max(2, env_int("RAG_RERANK_CANDIDATES", 20)),
        "timeout": max(0.5, env_float("RAG_RERANK_TIMEOUT", 3.0)),
        "api_key": (os.getenv("RAG_RERANK_API_KEY") or "").strip(),
    }


def rerank(
    query: str, texts: Sequence[str], config: Dict[str, Any]
) -> Optional[List[Tuple[int, float]]]:
    """[(index into texts, relevance score)] best first, or None on failure.

    Speaks the /v1/rerank shape llama.cpp, Jina and Cohere-compatible servers
    use: {"model", "query", "documents", "top_n"} -> {"results": [{"index",
    "relevance_score"}]}. A failure keeps the fused order: reranking is a
    quality step, never a reason to fail a turn.
    """
    import requests

    headers = {"Content-Type": "application/json"}
    if config.get("api_key"):
        headers["Authorization"] = f"Bearer {config['api_key']}"
    try:
        response = requests.post(
            config["url"],
            json={
                "model": config["model"],
                "query": query,
                "documents": list(texts),
                "top_n": len(texts),
            },
            headers=headers,
            timeout=config["timeout"],
        )
        response.raise_for_status()
        rows = response.json().get("results") or []
        ranked = [
            (
                int(row["index"]),
                float(row.get("relevance_score", row.get("score", 0.0))),
            )
            for row in rows
            if 0 <= int(row.get("index", -1)) < len(texts)
        ]
    except Exception as exc:
        logger.warning("rerank failed, keeping fused order: {}", type(exc).__name__)
        return None
    ranked.sort(key=lambda item: -item[1])
    return ranked or None
