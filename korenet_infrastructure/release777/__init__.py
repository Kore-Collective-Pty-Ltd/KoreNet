"""KoreNet 7.7.7 multi-site production install engine.

Implements the ``KORENET_777_MULTI_SITE_FULL_PRODUCTION_INSTALL_GO_LIVE``
manifest (``release/korenet-777/manifest.json``) as an evidence-driven
controller:

* ``manifest``   - load, digest-verify and invariant-check the manifest.
* ``workflows``  - validate and step the Treasury / Payroll workflow artifacts.
* ``receipts``   - append-only, hash-verified, lineage-checked receipt store.
* ``plan``       - install-sequence evaluation (per-site atomic stages).
* ``gonogo``     - GO / CONDITIONAL_GO / HOLD / NO_GO / ROLLBACK decisions.
* ``controller`` - the evidence controller flow (DISCOVER .. RECOMPUTE_GO_LIVE).
* ``domain``     - money, finality, mirror and card-data rules.

Nothing in this package deploys, enables traffic, moves money or publishes a
go-live receipt. Gated stages and gated workflow transitions are returned as
runbook proposals that must be executed through ``runbooks_execute`` with the
exact ``CONFIRM RUNBOOK EXECUTION: <runbookId>`` phrase and a passing PNR
preflight.
"""

from korenet_infrastructure.release777.canonical import (
    MoneyFormatError,
    canonical_json,
    compute_manifest_digest,
    parse_decimal_string,
    sha256_of,
)
from korenet_infrastructure.release777.controller import (
    ControllerError,
    EvidenceController,
)
from korenet_infrastructure.release777.gonogo import evaluate_go_no_go
from korenet_infrastructure.release777.manifest import (
    DEFAULT_MANIFEST_PATH,
    Finding,
    ManifestError,
    load_manifest,
    validate_manifest,
)
from korenet_infrastructure.release777.plan import evaluate_plan
from korenet_infrastructure.release777.receipts import (
    Receipt,
    ReceiptConflictError,
    ReceiptError,
    ReceiptIntegrityError,
    ReceiptLineageError,
    ReceiptStore,
    build_receipt,
)

__all__ = [
    "DEFAULT_MANIFEST_PATH",
    "ControllerError",
    "EvidenceController",
    "Finding",
    "ManifestError",
    "MoneyFormatError",
    "Receipt",
    "ReceiptConflictError",
    "ReceiptError",
    "ReceiptIntegrityError",
    "ReceiptLineageError",
    "ReceiptStore",
    "build_receipt",
    "canonical_json",
    "compute_manifest_digest",
    "evaluate_go_no_go",
    "evaluate_plan",
    "load_manifest",
    "parse_decimal_string",
    "sha256_of",
    "validate_manifest",
]
