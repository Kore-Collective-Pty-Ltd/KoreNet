"""Fail-closed guard for write endpoints with no backend — KoreNet anti-fabrication policy.

Vendored verbatim from services/shared/fabricated_write_guard.py so the
command-dashboard container image (whose Docker build context is this directory
only) can import it. Keep in sync with the shared copy.

A write endpoint that returns ``EXECUTED``, ``SETTLED``, ``ISSUED`` or
``RECONCILED`` without calling anything is indistinguishable, to its caller and
to anything downstream that stores the response, from an operation that really
happened. Several portal handlers additionally minted plausible artefacts — an
``0x``-prefixed transaction hash, a SWIFT UETR, a ``LICK-`` signature, a
contract address — which are precisely the values a reconciliation, an evidence
pack, or a screenshot would later be built on.

The policy is the same one the bank-acknowledgement guard enforces: an outcome
may only be reported by the system that produced it. Where a portal has no
wiring to that system, it must say so and refuse, rather than answer with a
shape that looks like success.

``unimplemented_write`` returns HTTP 501 and names the capability and the
backend that would have to be integrated for the endpoint to mean anything, so
the gap is diagnosable rather than silent.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

HTTP_NOT_IMPLEMENTED = 501


def unimplemented_write(
    capability: str,
    required_backend: str,
    *,
    previously: str = "",
) -> Tuple[Dict[str, Any], int]:
    """Refuse a write this service cannot actually perform.

    ``capability``       dotted name of the operation, e.g. ``treasury.transfer``.
    ``required_backend`` the service that must be integrated for it to work.
    ``previously``       what the fabricated response used to assert, so an
                         operator who relied on it can tell it was never real.
    """
    if not capability or not required_backend:
        raise ValueError("capability and required_backend are both required")

    payload: Dict[str, Any] = {
        "status": "NOT_IMPLEMENTED",
        "capability": capability,
        "requiredBackend": required_backend,
        "error": "no_backend_integration",
        "message": (
            f"This endpoint does not perform {capability}. It is not wired to "
            f"{required_backend}, so it cannot report an outcome."
        ),
        "policy": (
            "KoreNet anti-fabrication policy: an outcome may only be reported by "
            "the system that produced it. Returning a success shape without "
            "performing the work is prohibited."
        ),
    }

    if previously:
        payload["previouslyAsserted"] = previously
        payload["warning"] = (
            "This endpoint previously returned a fabricated success. Any value "
            "taken from it — transaction id, UETR, signature, balance, rate — is "
            "not evidence of anything and must not be used for reconciliation."
        )

    return payload, HTTP_NOT_IMPLEMENTED
