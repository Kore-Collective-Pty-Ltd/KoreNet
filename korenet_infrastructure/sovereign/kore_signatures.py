"""Shared signature-image resolution for Kore grant letter generators.

Every generator that renders signatory blocks resolves an image through
``signature_image_for`` so the same rules apply fleet-wide:

- Bryan Wayne Maiden / BW Maiden / Governor / Treasury / DAO / Kore Society
  -> assets/signatures/bw_maiden_signature.png
- General Benjii
  -> assets/signatures/general_benjii_signature.png
- Notary Public (or unknown) -> None (line left blank for wet signature)
"""
from __future__ import annotations

import os
import re
from typing import Optional

_SIG_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "signatures"
)
SIG_DIR = os.path.normpath(_SIG_DIR)

GOVERNOR_SIGNATURE = os.path.join(SIG_DIR, "bw_maiden_signature.png")
BENJII_SIGNATURE = os.path.join(SIG_DIR, "general_benjii_signature.png")
GOVERNOR_INITIALS = os.path.join(SIG_DIR, "bw_initials.png")
# White-ink variants for dark/branded surfaces
GOVERNOR_SIGNATURE_WHITE = os.path.join(SIG_DIR, "bw_maiden_signature_white.png")
BENJII_SIGNATURE_WHITE = os.path.join(SIG_DIR, "general_benjii_signature_white.png")
GOVERNOR_INITIALS_WHITE = os.path.join(SIG_DIR, "bw_initials_white.png")

_GOVERNOR_PAT = re.compile(
    r"maiden|bryan|governor|treasury|dao|kore\s+society|sovereign\s+(principal|authority)|"
    r"authoriz|cooperative",
    re.IGNORECASE,
)
_BENJII_PAT = re.compile(r"benjii", re.IGNORECASE)


def signature_image_for(name: str, role: str = "") -> Optional[str]:
    """Return the signature-image path for a signatory, or None for blank."""
    text = f"{name} {role}"
    if _BENJII_PAT.search(text):
        return BENJII_SIGNATURE if os.path.isfile(BENJII_SIGNATURE) else None
    if _GOVERNOR_PAT.search(text):
        return GOVERNOR_SIGNATURE if os.path.isfile(GOVERNOR_SIGNATURE) else None
    return None
