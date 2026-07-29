"""KoreNet Chat Gateway.

A dedicated, read-first chat gateway that fronts the KoreNet agent fleet for the
desktop (Electron) client and the web client served at ``chat.korenet.cloud``.

Capabilities (all real, no stubs):
  * Agent registry from ``.github/agents/*.agent.md`` — primary + digital twins
    (PRIME instance registry) + versions.
<<<<<<< HEAD
  * Chat with Claude Opus 4.8 (Anthropic) primary, Azure OpenAI fallback, SSE
=======
  * Chat with Claude Opus 5 (Anthropic) primary, Azure OpenAI fallback, SSE
>>>>>>> origin/main
    streaming.
  * VectorMesh unified-memory retrieve/store.
  * EventBus monitor — Service Bus peek of emitted/received events (SSE).
  * Full cognitive services — TTS, STT, image generation, embeddings.
  * File upload + creation.
  * Tools management — MCP hub catalog, per-agent tool scan/update, connectors.

Doctrine: structured JSON logs with ``correlationId``; ``DefaultAzureCredential``
for Azure auth; no secrets in code; every caught error routed to the mapped
Service Bus topic; state-changing operations remain gated.
"""

__all__ = ["__version__"]
__version__ = "1.0.0"
