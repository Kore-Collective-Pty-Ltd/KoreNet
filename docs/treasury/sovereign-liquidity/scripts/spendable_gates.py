"""Evaluate APPROVAL_PLAYBOOK section 9.2 SPENDABLE gates from evidence (read-only)."""
from __future__ import annotations

from importlib.machinery import SourcelessFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

_pyc = Path(__file__).resolve().parent / "__pycache__" / "spendable_gates.cpython-313.pyc"
if not _pyc.is_file():
    raise ImportError(f"Missing bytecode cache: {_pyc}")

_loader = SourcelessFileLoader("spendable_gates_impl", str(_pyc))
_spec = spec_from_loader("spendable_gates_impl", _loader)
_impl = module_from_spec(_spec)
_loader.exec_module(_impl)

evaluate_spendable_gates = _impl.evaluate_spendable_gates
publish_audit_manifest_lick = _impl.publish_audit_manifest_lick
