"""KoreNet Doc Vault — multi-audience document management inside the portal.

One canonical folder taxonomy (``taxonomy.yaml``), many SECURITY-TRIMMED views:

* **public**    — anonymous; sees only ``audiences ∋ public`` + ``status=published``
* **regulator** — KoreNet-managed guest grant; compliance subset across all banks
* **bank**      — KoreNet-managed guest grant scoped to one ``bank_scope``; never
                  sees another bank's documents
* **staff**     — portal operator session; sees the entire tree

Trimming is enforced server-side in :mod:`app.docvault.store` (never by display
filters/views alone). Every access produces a hash-chained audit event.
"""
from __future__ import annotations

from app.docvault import audit, auth, config, store, taxonomy

__all__ = ["audit", "auth", "config", "store", "taxonomy"]
