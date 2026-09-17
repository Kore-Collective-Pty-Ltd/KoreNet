"""Isolated import of the portal apps under ``services/``.

Several portals ship a module named ``korenet_auth`` and the repo root ships a different
module with the same name whose ``register_auth`` has no ``observability_service``
parameter. ``sys.modules`` is consulted before ``sys.path``, so once anything in the test
session imports the root copy, every later portal import in that process receives the wrong
module and fails with::

    TypeError: register_auth() got an unexpected keyword argument 'observability_service'

Prepending the portal directory to ``sys.path`` cannot fix that - the name is already bound.
The import has to happen with those names evicted, and restored afterwards so this helper
never becomes the next test's contamination. Production is unaffected: a portal runs with
its own directory leading ``sys.path`` and no root module ever gets imported.
"""

from __future__ import annotations

import importlib.util
import sys
from contextlib import contextmanager
from pathlib import Path
from types import ModuleType

# Names a portal ships its own copy of, which also exist at the repo root.
PORTAL_OWNED_MODULES = ("korenet_auth",)


@contextmanager
def portal_module_names_isolated(*extra_names: str):
    """Evict portal-shadowed module names for the duration of the block, then restore them."""
    names = (*PORTAL_OWNED_MODULES, *extra_names)
    evicted = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    try:
        yield
    finally:
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(evicted)


def load_portal_app(
    portal_dir: Path | str, module_name: str, *extra_names: str
) -> ModuleType:
    """Import ``<portal_dir>/app.py`` as ``module_name`` without root modules shadowing it."""
    portal_dir = Path(portal_dir)
    if str(portal_dir) not in sys.path:
        sys.path.insert(0, str(portal_dir))

    with portal_module_names_isolated(*extra_names):
        spec = importlib.util.spec_from_file_location(
            module_name, portal_dir / "app.py"
        )
        if spec is None or spec.loader is None:
            raise ImportError(
                f"Could not build an import spec for {portal_dir / 'app.py'}"
            )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

    return module
