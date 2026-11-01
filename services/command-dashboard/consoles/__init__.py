"""Self-registering portal consoles.

Each non-underscore module in this package must define ``register(app, page)``
and may define ``NAV``: a sequence of ``(section, label, path)`` sidebar entries.
Adding a console means adding one module here; ``app.py`` does not change.
"""

from __future__ import annotations

import importlib
import pkgutil
from typing import Callable, List, Tuple

from flask import Flask

NavEntry = Tuple[str, str, str]

_nav: List[NavEntry] = []


def nav_entries() -> List[NavEntry]:
    return list(_nav)


def register_all(app: Flask, page: Callable[[str, str, str], str]) -> List[str]:
    loaded = []
    for info in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{info.name}")
        module.register(app, page)
        _nav.extend(getattr(module, "NAV", ()))
        loaded.append(info.name)
    return loaded
