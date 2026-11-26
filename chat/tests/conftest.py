"""Shared setup for the chat tests.

- Async tests use ``@pytest.mark.anyio`` (the anyio plugin ships with anyio, a
  core dependency), so the suite needs no extra pytest plugin in CI.
- The Qwen tokenizer file is a deploy artifact that is not in git. When it is
  missing, tests count tokens with tiktoken's ``o200k_base`` instead, loaded
  offline from the copy litellm bundles. Production code stays strict and still
  refuses to start without the real tokenizer.
"""

from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def _fresh_answer_cache():
    """Cached answers must never leak from one test into the next."""
    from chat import answer_cache

    answer_cache.clear()
    yield
    answer_cache.clear()


class _TiktokenShim:
    """The two Tokenizer methods chat.tokenizer uses, backed by tiktoken."""

    def __init__(self) -> None:
        import tiktoken

        self._encoding = tiktoken.get_encoding("o200k_base")

    def encode(self, text: str, add_special_tokens: bool = False):
        return SimpleNamespace(ids=self._encoding.encode(text))

    def decode(self, ids) -> str:
        return self._encoding.decode(list(ids))


def _bundled_tiktoken_dir() -> str:
    import litellm

    return str(
        Path(litellm.__file__).resolve().parent / "litellm_core_utils" / "tokenizers"
    )


def pytest_configure(config) -> None:
    from chat import tokenizer

    configured = os.getenv(tokenizer.ENV_VAR, "").strip()
    real_path = Path(configured) if configured else tokenizer.VENDORED_PATH
    if real_path.is_file():
        return
    os.environ.setdefault("TIKTOKEN_CACHE_DIR", _bundled_tiktoken_dir())
    tokenizer._tok = _TiktokenShim()
