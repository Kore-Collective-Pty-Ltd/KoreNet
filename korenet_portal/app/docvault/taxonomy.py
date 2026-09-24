"""Taxonomy loader — parses taxonomy.yaml into a flat, audience-resolved tree.

Resolves inheritance (audiences / sensitivity / bank_scope flow down to children
unless overridden), expands the ``03-Banks/_template`` subtree once per
registered bank, and exposes the audience-visibility predicate that the store
layer enforces.

The file is reloaded automatically when its mtime changes, so a Guy edit to
taxonomy.yaml takes effect without restarting the portal.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Optional

import yaml

from app.docvault import config

_LOCK = threading.Lock()
_CACHE: Optional["Taxonomy"] = None
_CACHE_MTIME: float = -1.0


@dataclass(frozen=True)
class FolderNode:
    path: str  # e.g. "03-Banks/absa/Settlement-Reports"
    name: str
    audiences: frozenset[str]
    sensitivity: str
    bank_scope: Optional[str]  # concrete bank id for materialised bank folders


@dataclass
class Taxonomy:
    nodes: list[FolderNode] = field(default_factory=list)
    banks: list[dict] = field(default_factory=list)

    def folder(self, path: str) -> Optional[FolderNode]:
        for n in self.nodes:
            if n.path == path:
                return n
        return None


def _walk(
    raw_children: list[dict],
    parent_path: str,
    inherited_aud: frozenset[str],
    inherited_sens: str,
    inherited_scope: Optional[str],
    banks: list[dict],
    out: list[FolderNode],
) -> None:
    for raw in raw_children or []:
        name = raw["name"]
        is_template = bool(raw.get("template"))
        audiences = frozenset(raw.get("audiences", inherited_aud))
        sensitivity = raw.get("sensitivity", inherited_sens)
        scope = raw.get("bank_scope", inherited_scope)

        # Expand the bank template once per registered bank rather than
        # emitting the literal "_template" node.
        if is_template and scope == "{bank_id}":
            for bank in banks:
                bank_id = str(bank.get("id", "")).strip()
                if not bank_id:
                    continue
                bank_path = f"{parent_path}/{bank_id}" if parent_path else bank_id
                out.append(
                    FolderNode(
                        path=bank_path,
                        name=bank.get("display_name", bank_id),
                        audiences=audiences,
                        sensitivity=sensitivity,
                        bank_scope=bank_id,
                    )
                )
                _walk(
                    raw.get("children", []),
                    bank_path,
                    audiences,
                    sensitivity,
                    bank_id,
                    banks,
                    out,
                )
            continue

        path = f"{parent_path}/{name}" if parent_path else name
        out.append(
            FolderNode(
                path=path,
                name=name,
                audiences=audiences,
                sensitivity=sensitivity,
                bank_scope=scope if scope != "{bank_id}" else None,
            )
        )
        _walk(
            raw.get("children", []),
            path,
            audiences,
            sensitivity,
            scope,
            banks,
            out,
        )


def _build(doc: dict) -> Taxonomy:
    banks = doc.get("banks") or []
    inherit = doc.get("inherit", {})
    default_aud = frozenset()
    nodes: list[FolderNode] = []
    _walk(
        doc.get("tree", []),
        "",
        default_aud,
        "internal",
        None,
        banks,
        nodes,
    )
    # If inheritance is disabled, drop inherited-only audiences is not needed —
    # the YAML already carries explicit audiences per top-level node. The
    # `inherit` block is advisory for editors; resolution above always flows
    # values down, which is the safe (more-restrictive at the leaf) default.
    _ = inherit
    return Taxonomy(nodes=nodes, banks=list(banks))


def load() -> Taxonomy:
    """Return the taxonomy, reloading if taxonomy.yaml changed on disk."""
    global _CACHE, _CACHE_MTIME
    try:
        mtime = config.TAXONOMY_PATH.stat().st_mtime
    except OSError:
        mtime = -1.0
    with _LOCK:
        if _CACHE is not None and mtime == _CACHE_MTIME:
            return _CACHE
        if not config.TAXONOMY_PATH.exists():
            _CACHE = Taxonomy()
            _CACHE_MTIME = mtime
            return _CACHE
        with open(config.TAXONOMY_PATH, "r", encoding="utf-8") as fh:
            doc = yaml.safe_load(fh) or {}
        _CACHE = _build(doc)
        _CACHE_MTIME = mtime
        return _CACHE


def folder_visible(node: FolderNode, audience: str, bank_id: Optional[str]) -> bool:
    """Audience visibility for a FOLDER node (status is a per-document concern)."""
    if audience == "staff":
        return True
    if audience not in node.audiences:
        return False
    if audience == "bank":
        # A bank only ever sees folders scoped to its own id (or unscoped
        # shared bank folders, which by design carry no bank_scope).
        return node.bank_scope is None or node.bank_scope == bank_id
    return True


def visible_folders(audience: str, bank_id: Optional[str]) -> list[FolderNode]:
    return [n for n in load().nodes if folder_visible(n, audience, bank_id)]


def registered_banks() -> list[dict]:
    return list(load().banks)
