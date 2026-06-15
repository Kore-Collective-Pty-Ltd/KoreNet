"""Platform wiring: Service Bus, Event Hub, fleet heartbeat, Graph/Teams."""
from __future__ import annotations

from importlib.machinery import SourcelessFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

_pyc = Path(__file__).resolve().parent / "__pycache__" / "platform_wiring.cpython-313.pyc"
if not _pyc.is_file():
    raise ImportError(f"Missing bytecode cache: {_pyc}")

_loader = SourcelessFileLoader("platform_wiring_impl", str(_pyc))
_spec = spec_from_loader("platform_wiring_impl", _loader)
_impl = module_from_spec(_spec)
_loader.exec_module(_impl)

wire_platform_integrations = _impl.wire_platform_integrations
