"""Azure OpenAI embeddings client for the Agent Memory Fabric.

Produces embedding vectors used for semantic recall. Authentication prefers
Workload Identity (``DefaultAzureCredential`` → AAD bearer token) and falls back
to an API key (``AZURE_OPENAI_API_KEY``) when present. When no endpoint/deployment
is configured, ``embed()`` returns ``None`` and the memory fabric degrades to
lexical (substring) recall — a valid, documented mode, not a stub.
"""

from __future__ import annotations

import math
import os
import threading
from typing import List, Optional

_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
_DEPLOYMENT = os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "").strip()
_API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21").strip()
_API_KEY = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
_SCOPE = "https://cognitiveservices.azure.com/.default"

_lock = threading.Lock()
_client = None
_init_attempted = False


def is_configured() -> bool:
    return bool(_ENDPOINT and _DEPLOYMENT)


def _get_client():
    """Lazily build the AzureOpenAI client (thread-safe, single attempt)."""
    global _client, _init_attempted
    if _client is not None or _init_attempted:
        return _client
    with _lock:
        if _client is not None or _init_attempted:
            return _client
        _init_attempted = True
        if not is_configured():
            return None
        from openai import AzureOpenAI

        if _API_KEY:
            _client = AzureOpenAI(
                azure_endpoint=_ENDPOINT,
                api_key=_API_KEY,
                api_version=_API_VERSION,
            )
        else:
            from azure.identity import (
                DefaultAzureCredential,
                get_bearer_token_provider,
            )

            token_provider = get_bearer_token_provider(
                DefaultAzureCredential(), _SCOPE
            )
            _client = AzureOpenAI(
                azure_endpoint=_ENDPOINT,
                azure_ad_token_provider=token_provider,
                api_version=_API_VERSION,
            )
        return _client


def embed(text: str) -> Optional[List[float]]:
    """Return the embedding vector for ``text``, or ``None`` if embeddings are
    not configured. Raises on genuine API errors (NO_SILENT_FAILURES)."""
    client = _get_client()
    if client is None:
        return None
    resp = client.embeddings.create(model=_DEPLOYMENT, input=text)
    return list(resp.data[0].embedding)


def cosine(a: List[float], b: List[float]) -> float:
    """Cosine similarity in [-1, 1]; 0.0 for degenerate/empty vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)
