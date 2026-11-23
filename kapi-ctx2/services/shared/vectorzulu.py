"""VectorZulu — the KoreNet interop / translation layer.

Doctrine (2026-07-04):
    ROLE=TRANSLATION_LAYER, VALIDATE_KOREID, PRESERVE_HASH, PRESERVE_SIGNATURE,
    MAINTAIN_LINEAGE, TRANSLATE_SCHEMA, BLOCK_INVALID_INPUT.

VectorZulu sits on every boundary where a record crosses between schemas (internal
<-> external, service <-> service). For each record it:
  * validates the KoreID and refuses anything invalid (VALIDATE_KOREID /
    BLOCK_INVALID_INPUT);
  * carries the KoreID through untouched so its committed hash survives the
    translation (PRESERVE_HASH);
  * carries the signature through untouched, refusing a present-but-empty
    signature (PRESERVE_SIGNATURE + NO_SIGNATURE_NO_TRUST);
  * preserves the parent-link lineage (MAINTAIN_LINEAGE);
  * maps source fields to the target schema, applying optional transforms
    (TRANSLATE_SCHEMA).

Pure standard library, fully offline-testable. Fail-closed (NO_SILENT_FAILURES):
every rule violation raises rather than dropping data quietly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional, Sequence

import koreid
from koreid import GENESIS_ROOT, KoreIdError

__all__ = [
    "VectorZuluError",
    "FieldRule",
    "SchemaMap",
    "TranslationResult",
    "VectorZulu",
]


class VectorZuluError(Exception):
    """Raised when a record cannot be safely translated (BLOCK_INVALID_INPUT)."""


@dataclass(frozen=True)
class FieldRule:
    """One source->target field mapping, with an optional value transform."""

    source: str
    target: str
    transform: Optional[Callable[[Any], Any]] = None
    required: bool = True


@dataclass(frozen=True)
class SchemaMap:
    """A named collection of field rules describing a target schema."""

    name: str
    rules: Sequence[FieldRule]


@dataclass(frozen=True)
class TranslationResult:
    kore_id: str
    output: Dict[str, Any]
    lineage_parent: Optional[str]
    signed: bool


class VectorZulu:
    """Schema translator that preserves KoreID hash, signature and lineage."""

    def __init__(
        self,
        *,
        koreid_field: str = "kore_id",
        signature_field: str = "signature",
        parent_field: str = "parent_kore_id",
        require_signature: bool = True,
    ) -> None:
        self.koreid_field = koreid_field
        self.signature_field = signature_field
        self.parent_field = parent_field
        self.require_signature = require_signature

    def translate(
        self, record: Mapping[str, Any], schema: SchemaMap
    ) -> TranslationResult:
        """Translate ``record`` into ``schema``, preserving identity/trust invariants."""
        if not isinstance(record, Mapping):
            raise VectorZuluError(
                f"record must be a mapping, got {type(record).__name__}"
            )

        # VALIDATE_KOREID / BLOCK_INVALID_INPUT
        try:
            kid = koreid.require_koreid(
                record, self.koreid_field, context=f"vectorzulu:{schema.name}"
            )
        except KoreIdError as exc:
            raise VectorZuluError(f"blocked invalid input: {exc}") from exc

        out: Dict[str, Any] = {}

        # TRANSLATE_SCHEMA
        for rule in schema.rules:
            if rule.source not in record:
                if rule.required:
                    raise VectorZuluError(
                        f"blocked invalid input: missing required field {rule.source!r} for schema {schema.name!r}"
                    )
                continue
            value = record[rule.source]
            try:
                out[rule.target] = rule.transform(value) if rule.transform else value
            except Exception as exc:  # a failing transform must not silently drop data
                raise VectorZuluError(
                    f"transform failed for {rule.source!r}->{rule.target!r}: {exc}"
                ) from exc

        # PRESERVE_HASH — the KoreID (and its committed hash) is carried unchanged.
        out[self.koreid_field] = kid

        # PRESERVE_SIGNATURE (+ NO_SIGNATURE_NO_TRUST)
        signed = False
        if self.signature_field in record:
            sig = record[self.signature_field]
            if not sig:
                raise VectorZuluError(
                    "blocked invalid input: empty signature (PRESERVE_SIGNATURE)"
                )
            out[self.signature_field] = sig
            signed = True
        elif self.require_signature:
            raise VectorZuluError(
                f"blocked invalid input: missing signature field {self.signature_field!r} (NO_SIGNATURE_NO_TRUST)"
            )

        # MAINTAIN_LINEAGE
        parent = record.get(self.parent_field)
        if parent is not None:
            if parent != GENESIS_ROOT and not koreid.is_valid(parent):
                raise VectorZuluError(
                    f"blocked invalid input: invalid lineage parent {parent!r} (MAINTAIN_LINEAGE)"
                )
            out[self.parent_field] = parent

        return TranslationResult(
            kore_id=kid, output=out, lineage_parent=parent, signed=signed
        )
