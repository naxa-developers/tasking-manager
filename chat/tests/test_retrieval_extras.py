from __future__ import annotations

from types import SimpleNamespace

from llama_index.core.schema import TextNode

from chat import retrieval_extras
from chat.retrieval import Retriever, ScoredNode
from chat.retrieval_extras import expand_keywords, rerank


def _node(nid: str, doc: str, index: int, text: str = "text") -> TextNode:
    return TextNode(
        text=text,
        id_=nid,
        metadata={"doc_id": doc, "chunk_index": index, "status": "published"},
    )


def test_keyword_expansion_adds_the_words_the_docs_use() -> None:
    expanded = expand_keywords("How do I check out a square and then reject it?")
    assert "lock" in expanded and "task" in expanded and "invalidate" in expanded
    assert expand_keywords("How do I validate?") == "How do I validate?"


def test_the_passage_after_the_best_one_is_appended_once() -> None:
    nodes = [_node("a", "d", 0), _node("b", "d", 1), _node("c", "e", 0)]
    retriever = Retriever(nodes, {n.id_: n for n in nodes}, None)
    results = retriever._with_neighbour([ScoredNode(node=nodes[0], vector_score=0.9)])
    assert [r.node.id_ for r in results] == ["a", "b"]
    assert results[1].neighbour is True
    # Already present: nothing added.
    again = retriever._with_neighbour(results)
    assert [r.node.id_ for r in again] == ["a", "b"]


def test_rerank_orders_by_relevance_and_survives_failure(monkeypatch) -> None:
    import requests

    def fake_post(url, json, headers, timeout):
        assert url.endswith("/rerank") and json["query"] == "q"
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "results": [
                    {"index": 0, "relevance_score": 0.1},
                    {"index": 1, "relevance_score": 0.8},
                ]
            },
        )

    config = {"url": "http://r/v1/rerank", "model": "m", "timeout": 1, "api_key": ""}
    monkeypatch.setattr(requests, "post", fake_post)
    assert rerank("q", ["x", "y"], config) == [(1, 0.8), (0, 0.1)]

    def broken(*args, **kwargs):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "post", broken)
    assert rerank("q", ["x", "y"], config) is None


def test_reranking_is_off_unless_configured(monkeypatch) -> None:
    monkeypatch.delenv("RAG_RERANK_API_BASE", raising=False)
    assert retrieval_extras.rerank_config() is None
    monkeypatch.setenv("RAG_RERANK_API_BASE", "http://reranker:8002/v1")
    assert retrieval_extras.rerank_config()["url"] == "http://reranker:8002/v1/rerank"
