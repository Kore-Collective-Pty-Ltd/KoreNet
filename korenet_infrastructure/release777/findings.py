"""Validation finding shared by manifest and workflow checks."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict

ERROR = "ERROR"
WARNING = "WARNING"


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    path: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def error(code: str, path: str, message: str) -> Finding:
    return Finding(code, ERROR, path, message)
