#!/usr/bin/env python3
"""Independent agent-attestation verifier CLI (G-P0-021).

READ-ONLY. ARMS NOTHING. MUTATES NOTHING.

    python Scripts/verify_agent_attestation.py --attestation attestation.json
    cat attestation.json | python Scripts/verify_agent_attestation.py

Exit 0 = every claim survived independent recomputation.
Exit 2 = at least one did not, or the attestation could not be evaluated.

Truth is computed from the repository, not from the agent. See
Scripts/assertion_provenance/verify.py for the anti-cooperation invariants.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from assertion_provenance.verify import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
