from __future__ import annotations

import json
import os
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


from dotenv import load_dotenv  # type: ignore
from llama_index.embeddings.litellm import LiteLLMEmbedding  # type: ignore

from chat.env import env_float, env_int, env_optional

load_dotenv(Path(__file__).resolve().parents[1] / "tasking-manager.env", override=False)


# LiteLLM / embedding


# Per-model instruction prefixes: query at retrieval time, doc at index time.
MODEL_PREFIXES: dict = {
    "Qwen/Qwen3-Embedding-0.6B": (
        "Instruct: Given a question about the HOT Tasking Manager, retrieve relevant documentation passages that answer the question\nQuery: ",
        "",
    ),
    # EmbeddingGemma's document format is "title: {title} | text: {text}":
    # the real title (not "none") measurably helps retrieval.
    "embeddinggemma-2": (
        "task: search result | query: ",
        "title: {title} | text: ",
    ),
}


def lookup_model_prefixes(model: str) -> tuple:
    """Return (query_prefix, doc_prefix) for an embedding model id."""
    mid = (model or "").strip()
    if mid in MODEL_PREFIXES:
        return MODEL_PREFIXES[mid]
    # Allow "<provider>/<id>" variants to resolve to the bare-id entry.
    for key, prefixes in MODEL_PREFIXES.items():
        if mid.endswith("/" + key) or mid.endswith(key):
            return prefixes
    return ("", "")


@dataclass(frozen=True)
class EmbeddingConfig:
    model: str  # litellm embedding model id (required: EMBEDDING_MODEL)
    dimension: int  # embedding dimension (required: EMBEDDING_DIMENSION)
    api_key: Optional[str]
    api_base: Optional[str]
    query_prefix: str = ""  # prepended to queries at retrieval time
    doc_prefix: str = ""  # prepended to chunk texts at index time

    def require_api_key(self) -> str:
        if not self.api_key:
            raise RuntimeError(
                "Embedding API key is not configured — set LLM_API_KEY (or LITELLM_API_KEY) "
                "in tasking-manager.env (see example.env TMBot section). "
                f"model={self.model} dim={self.dimension}"
            )
        return self.api_key

    def apply_doc_prefix(self, text: str, title: Optional[str] = None) -> str:
        if not self.doc_prefix:
            return text
        prefix = self.doc_prefix.replace("{title}", (title or "none").replace("|", "/"))
        return f"{prefix}{text}"

    def document_text(
        self, text: str, metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """What gets embedded for one chunk: its title in the model's document
        prefix, and its heading path when the chunk sits under parent headings
        (so "Step 1" is embedded as "Mapping a task > Step 1")."""
        meta = metadata or {}
        path = str(meta.get("node_heading_path") or "")
        body = text
        if " > " in path and not text.startswith(path):
            body = f"{path}\n\n{text}"
        return self.apply_doc_prefix(body, meta.get("title"))


def get_embedding_config() -> EmbeddingConfig:
    model = (env_optional("EMBEDDING_MODEL") or "").strip()
    if not model:
        raise RuntimeError(
            "Embedding model is not configured — set EMBEDDING_MODEL in "
            "tasking-manager.env (see example.env TMBot section)."
        )
    dimension = env_int("EMBEDDING_DIMENSION", 0)
    if dimension <= 0:
        raise RuntimeError(
            "Embedding dimension is not configured — set EMBEDDING_DIMENSION in "
            "tasking-manager.env to match the indexed vectors (see example.env "
            "TMBot section)."
        )
    api_key = env_optional("LLM_API_KEY", "LITELLM_API_KEY")
    api_base = env_optional("EMBEDDING_API_BASE", "LLM_API_BASE", "LITELLM_API_BASE")
    reg_q, reg_d = lookup_model_prefixes(model)
    query_prefix = os.getenv("EMBEDDING_QUERY_PREFIX", reg_q)
    doc_prefix = os.getenv("EMBEDDING_DOC_PREFIX", reg_d)
    return EmbeddingConfig(
        model=model,
        dimension=dimension,
        api_key=api_key,
        api_base=api_base,
        query_prefix=query_prefix,
        doc_prefix=doc_prefix,
    )


@dataclass(frozen=True)
class GenerationConfig:
    model: str  # litellm model id (required: LITELLM_MODEL / GENERATION_MODEL)
    api_key: Optional[str]
    api_base: Optional[str]
    temperature: float
    max_tokens: Optional[int]
    timeout: float
    drop_params: bool = True
    num_retries: int = 2
    # Provider body merged into every generation request. Disables Qwen3's
    # thinking mode on Ollama, which otherwise spends the budget before answering.
    extra_body: Dict[str, object] = field(default_factory=dict)

    def require_api_key(self) -> str:
        if not self.api_key:
            raise RuntimeError(
                "Generation API key is not configured — set LLM_API_KEY (or LITELLM_API_KEY) "
                f"in tasking-manager.env (see example.env TMBot section). model={self.model}"
            )
        return self.api_key


def get_generation_config() -> GenerationConfig:
    model = env_optional("LITELLM_MODEL", "GENERATION_MODEL")
    if not model:
        raise RuntimeError(
            "Generation model is not configured — set LITELLM_MODEL (or "
            "GENERATION_MODEL) in tasking-manager.env (see example.env TMBot "
            "section)."
        )
    model = model.strip()
    api_key = env_optional("LLM_API_KEY", "LITELLM_API_KEY")
    api_base = env_optional("GENERATION_API_BASE", "LLM_API_BASE", "LITELLM_API_BASE")
    temp = env_float("LITELLM_TEMPERATURE", 0.2)
    # Answers are short by design; an uncapped answer once took 240 s on CPU.
    raw_max_tokens = env_int("LITELLM_MAX_TOKENS", 600)
    max_tokens = raw_max_tokens if raw_max_tokens > 0 else None
    timeout = env_float("LITELLM_TIMEOUT", 30.0)
    num_retries = max(0, env_int("LITELLM_NUM_RETRIES", 2))
    return GenerationConfig(
        model=model,
        api_key=api_key,
        api_base=api_base,
        temperature=temp,
        max_tokens=max_tokens,
        timeout=timeout,
        num_retries=num_retries,
        extra_body=_json_env("RAG_GENERATION_EXTRA_BODY"),
    )


@dataclass(frozen=True)
class RouterConfig:
    """Routing model settings; generation settings are the defaults."""

    model: str
    api_key: Optional[str] = None
    api_base: Optional[str] = None
    temperature: float = 0.0
    max_tokens: int = 192
    timeout: float = 30.0
    extra_body: Dict[str, object] = field(default_factory=dict)


def _json_env(name: str) -> Dict[str, object]:
    """JSON object from an env var; empty dict when unset or malformed."""
    raw = (os.getenv(name) or "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def _router_extra_body() -> Dict[str, object]:
    """Optional provider body merged into the routing request."""
    raw = (os.getenv("RAG_ROUTER_EXTRA_BODY") or "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def get_router_config() -> RouterConfig:
    """Routing settings defaulting to the generation model and endpoint."""
    try:
        generation = get_generation_config()
    except RuntimeError:
        generation = None
    override_model = env_optional("RAG_ROUTER_MODEL")
    model = (
        override_model or (generation.model if generation is not None else "")
    ).strip()
    if not model:
        raise RuntimeError(
            "Router model is not configured — set RAG_ROUTER_MODEL or "
            "LITELLM_MODEL in tasking-manager.env (see example.env TMBot section)."
        )
    # Inherit the generation endpoint/key only when routing uses that same
    # model. A model override must not inherit a local generation base URL.
    same_as_generation = generation is not None and model == generation.model
    return RouterConfig(
        model=model,
        api_key=env_optional("RAG_ROUTER_API_KEY")
        or (generation.api_key if same_as_generation else None)
        or env_optional("LLM_API_KEY", "LITELLM_API_KEY"),
        api_base=env_optional("RAG_ROUTER_API_BASE")
        or (generation.api_base if same_as_generation else None),
        temperature=0.0,
        max_tokens=env_int("RAG_ROUTER_MAX_TOKENS", 192),
        timeout=env_float(
            "RAG_ROUTER_TIMEOUT",
            generation.timeout if same_as_generation else 30.0,
        ),
        extra_body=_router_extra_body(),
    )


# pgvector


@dataclass(frozen=True)
class PGVectorConfig:
    host: str
    port: int
    database: str
    user: str
    password: str
    table_name: str
    embed_dim: int


def get_pgvector_config(embed_dim: Optional[int] = None) -> PGVectorConfig:
    # PGVECTOR_* wins; POSTGRES_* fallback lets deployments reuse the RDS creds.
    host = os.getenv("PGVECTOR_HOST") or os.getenv("POSTGRES_ENDPOINT") or "localhost"
    # tm-db single DB
    port = env_int("PGVECTOR_PORT", env_int("POSTGRES_PORT", 5432))
    database = (
        os.getenv("PGVECTOR_DATABASE")
        or os.getenv("PGVECTOR_DB")
        or os.getenv("POSTGRES_DB")
        or "rag"
    )
    user = os.getenv("PGVECTOR_USER") or os.getenv("POSTGRES_USER") or "rag"
    password = os.getenv("PGVECTOR_PASSWORD") or os.getenv("POSTGRES_PASSWORD") or "rag"
    table_name = os.getenv("PGVECTOR_TABLE", "kb_nodes")
    if embed_dim is None:
        embed_dim = get_embedding_config().dimension
    return PGVectorConfig(
        host=host,
        port=port,
        database=database,
        user=user,
        password=password,
        table_name=table_name,
        embed_dim=embed_dim,
    )


# LlamaIndex embedding model — official LiteLLM integration (provider-agnostic)

# Recent query embeddings, per worker: a repeated or popular question skips
# the embedding round trip. Retrieval runs in threads, hence the lock.
_QUERY_CACHE: "OrderedDict[tuple, List[float]]" = OrderedDict()
_QUERY_CACHE_LOCK = threading.Lock()
_QUERY_CACHE_SIZE = 512


class LiteLLMEmbeddingAdapter(LiteLLMEmbedding):
    """Official LlamaIndex LiteLLMEmbedding plus instruction prefixes."""

    api_base: Optional[str] = None
    query_prefix: str = ""
    doc_prefix: str = ""

    @staticmethod
    def _prefixed(prefix: str, text: str) -> str:
        return f"{prefix}{text}" if prefix else text

    def _get_query_embedding(self, query: str) -> List[float]:
        text = self._prefixed(self.query_prefix, query)
        key = (self.model_name, text)
        with _QUERY_CACHE_LOCK:
            cached = _QUERY_CACHE.get(key)
            if cached is not None:
                _QUERY_CACHE.move_to_end(key)
                return cached
        vector = super()._get_query_embedding(text)
        with _QUERY_CACHE_LOCK:
            _QUERY_CACHE[key] = vector
            while len(_QUERY_CACHE) > _QUERY_CACHE_SIZE:
                _QUERY_CACHE.popitem(last=False)
        return vector

    def _doc(self, text: str) -> str:
        return self._prefixed(self.doc_prefix.replace("{title}", "none"), text)

    def _get_text_embedding(self, text: str) -> List[float]:
        return super()._get_text_embedding(self._doc(text))

    def _get_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        return super()._get_text_embeddings([self._doc(text) for text in texts])


def get_embedding_model() -> LiteLLMEmbeddingAdapter:
    """Return a LlamaIndex-compatible embedding model via LiteLLM."""
    cfg = get_embedding_config()
    cfg.require_api_key()
    return LiteLLMEmbeddingAdapter(
        model_name=cfg.model,
        api_key=cfg.api_key or "",
        api_base=cfg.api_base,
        query_prefix=cfg.query_prefix,
        doc_prefix=cfg.doc_prefix,
    )


def get_vector_store(table_name: Optional[str] = None, embed_dim: Optional[int] = None):  # type: ignore[no-untyped-def]
    pg_cfg = get_pgvector_config(embed_dim=embed_dim)
    if table_name:
        pg_cfg = PGVectorConfig(
            host=pg_cfg.host,
            port=pg_cfg.port,
            database=pg_cfg.database,
            user=pg_cfg.user,
            password=pg_cfg.password,
            table_name=table_name,
            embed_dim=pg_cfg.embed_dim,
        )
    try:
        from llama_index.vector_stores.postgres import PGVectorStore  # type: ignore
    except ImportError as e:
        raise ImportError(
            "llama-index-vector-stores-postgres not installed. "
            "Install requirements.txt (project root) / pyproject.toml "
            f"({e})"
        ) from e
    return PGVectorStore.from_params(
        database=pg_cfg.database,
        host=pg_cfg.host,
        password=pg_cfg.password,
        port=pg_cfg.port,
        user=pg_cfg.user,
        table_name=pg_cfg.table_name,
        embed_dim=pg_cfg.embed_dim,
    )


def get_db_connection():  # type: ignore[no-untyped-def]
    pg_cfg = get_pgvector_config()
    try:
        import psycopg  # type: ignore

        return psycopg.connect(
            host=pg_cfg.host,
            port=pg_cfg.port,
            dbname=pg_cfg.database,
            user=pg_cfg.user,
            password=pg_cfg.password,
        )
    except ImportError:
        pass
    try:
        import psycopg2  # type: ignore

        return psycopg2.connect(
            host=pg_cfg.host,
            port=pg_cfg.port,
            dbname=pg_cfg.database,
            user=pg_cfg.user,
            password=pg_cfg.password,
        )
    except ImportError as e:
        raise ImportError("psycopg or psycopg2 required (psycopg[binary])") from e


def validate_chat_config() -> None:
    """Fail fast when the chat model configuration is incomplete."""
    get_generation_config()
    get_router_config()
    get_embedding_config()


def model_slot_body(env_name: str) -> Dict[str, Any]:
    """Pin calls to one llama.cpp slot so its prompt cache keeps the prefix.

    The router and the answer call have different fixed prefixes; with one
    shared slot each call evicts the other's cache. Set RAG_ROUTER_SLOT and
    RAG_GENERATION_SLOT to different slots (llama.cpp with --parallel >= 2).
    Only for llama.cpp: other providers reject these fields.
    """
    raw = (os.getenv(env_name) or "").strip()
    if not raw:
        return {}
    try:
        return {"id_slot": int(raw), "cache_prompt": True}
    except ValueError:
        return {}
