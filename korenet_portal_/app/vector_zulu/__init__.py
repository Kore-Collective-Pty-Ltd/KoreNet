"""Vector Zulu tenant onboarding — credential intake + letter generation.

Implements the SharePoint-equivalent flow natively inside the FastAPI portal:

* a public overview page (``/vector-zulu``)
* tenant submission UX (``/vector-zulu/intake``) — gated by one-time
  invitation tokens issued by bank-side processors
* bank-side admin UX (``/vector-zulu/admin``) — gated by a dedicated
  bank-operator user table with three roles: ``owner``, ``processor``,
  ``auditor``
* a Word template (``app/templates/word/vector-zulu-tenant-letter.docx``)
  rendered via ``docxtpl`` and converted to PDF via headless LibreOffice
  inside the portal container

All filesystem access uses :mod:`app.vector_zulu.intake` which enforces
per-tenant folder isolation (no path traversal, no cross-tenant reads).
Every write produces a LICK-signed append-only audit event in the
tenant's ``audit.jsonl``.
"""

from app.vector_zulu import auth, credentials, intake, letter, routes

__all__ = ["auth", "credentials", "intake", "letter", "routes"]
