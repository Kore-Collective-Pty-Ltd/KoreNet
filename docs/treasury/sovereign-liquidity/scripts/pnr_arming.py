"""PNR GO-LIVE arming for sovereign liquidity production deploy."""
from __future__ import annotations

from importlib.machinery import SourcelessFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

_pyc = Path(__file__).resolve().parent / "__pycache__" / "pnr_arming.cpython-313.pyc"
if not _pyc.is_file():
    raise ImportError(f"Missing bytecode cache: {_pyc}")

_loader = SourcelessFileLoader("pnr_arming_impl", str(_pyc))
_spec = spec_from_loader("pnr_arming_impl", _loader)
_impl = module_from_spec(_spec)
_loader.exec_module(_impl)

arm_pnr_for_sovereign_liquidity = _impl.arm_pnr_for_sovereign_liquidity
