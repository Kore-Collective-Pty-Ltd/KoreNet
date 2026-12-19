<<<<<<< origin/main
#!/usr/bin/env python3
"""Upgrade in-memory scaffold services to PostgreSQL-backed persistence."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "korenet_infrastructure" / "services"

IMPORT_LINE = (
    "from korenet_infrastructure.services.scaffold_persistence import "
    "ScaffoldPersistedDict, ScaffoldPersistedRecords\n"
)


def service_name_from_path(path: Path) -> str:
    return path.stem


def infer_service_class(text: str) -> str | None:
    candidates: list[str] = []
    for match in re.finditer(r"^class (\w+):", text, re.MULTILINE):
        name = match.group(1)
        if name.endswith("Item") or "Record" in name:
            continue
        candidates.append(name)
    return candidates[-1] if candidates else None


def infer_record_class(text: str) -> str | None:
    for match in re.finditer(r"^class (\w+):", text, re.MULTILINE):
        name = match.group(1)
        if name.endswith("Item") or "Record" in name:
            return name
    match = re.search(r"^@dataclass\s*\nclass (\w+)", text, re.MULTILINE)
    return match.group(1) if match else None


def _ensure_import(text: str) -> str:
    if IMPORT_LINE.strip() in text:
        return text
    if "from __future__ import annotations" in text:
        return text.replace(
            "from __future__ import annotations\n",
            "from __future__ import annotations\n" + IMPORT_LINE,
            1,
        )
    insert_at = text.find("\n\n", text.find('"""', text.find('"""') + 3) + 3)
    if insert_at == -1:
        insert_at = (
            text.find("\nfrom ") if "from " in text[:200] else text.find("\nimport ")
        )
    if insert_at == -1:
        insert_at = 0
    return text[:insert_at] + "\n" + IMPORT_LINE + text[insert_at:]


def _fix_import_order(text: str) -> str:
    """Ensure __future__ import precedes scaffold persistence import."""
    if "from __future__ import annotations" not in text:
        return text
    if text.find("from __future__ import annotations") < text.find(IMPORT_LINE.strip()):
        return text
    text = text.replace(IMPORT_LINE, "")
    return _ensure_import(text)


def upgrade_dict_scaffold(path: Path, dry_run: bool = False) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    if "ScaffoldPersistedDict" in text:
        return False
    if not re.search(r"self\._items\s*(?::[^=]+)?=\s*\{\}", text):
        return False

    record_cls = infer_record_class(text)
    if not record_cls:
        return False

    svc = service_name_from_path(path)
    id_field = "item_id" if "item_id" in text else "record_id"
    text = _ensure_import(text)

    line_pattern = re.compile(
        rf"(\s+)self\._items(?:: Dict\[str, {re.escape(record_cls)}\])? = \{{\}}\s*$",
        re.MULTILINE,
    )
    replacement = rf"\1self._items = ScaffoldPersistedDict('{svc}', {record_cls}, id_field='{id_field}')"
    new_text, count = line_pattern.subn(replacement, text, count=1)
    if count == 0:
        line_pattern2 = re.compile(
            r"(\s+)self\._items(?::[^=]+)? = \{\}\s*$", re.MULTILINE
        )
        new_text, count = line_pattern2.subn(replacement, text, count=1)
    if count == 0:
        return False

    if not dry_run:
        path.write_text(new_text, encoding="utf-8")
    return True


def upgrade_portal_scaffold(path: Path, dry_run: bool = False) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    if "ScaffoldPersistedRecords" in text:
        return False
    if not re.search(r"self\._records\s*(?::[^=]+)?=\s*\[\]", text):
        return False

    record_cls = infer_record_class(text)
    if not record_cls:
        return False

    svc = service_name_from_path(path)
    id_field = "record_id" if "record_id" in text else "item_id"
    text = _ensure_import(text)

    line_pattern = re.compile(
        rf"(\s+)self\._records(?:: List\[{re.escape(record_cls)}\])? = \[\]\s*$",
        re.MULTILINE,
    )
    replacement = rf"\1self._records = ScaffoldPersistedRecords('{svc}', {record_cls}, id_field='{id_field}')"
    new_text, count = line_pattern.subn(replacement, text, count=1)
    if count == 0:
        line_pattern2 = re.compile(
            r"(\s+)self\._records(?::[^=]+)? = \[\]\s*$", re.MULTILINE
        )
        new_text, count = line_pattern2.subn(replacement, text, count=1)
    if count == 0:
        return False

    if "self._audit" in new_text:
        new_text = re.sub(
            r"\s+self\._audit: List\[Dict\[str, Any\]\] = \[\]",
            "",
            new_text,
            count=1,
        )
        new_text = re.sub(
            r"(\s+)self\._records\.append\((\w+)\)\s*\n\s+self\._audit\.append\(\{\"action\": \"CREATE\".*?\}\)",
            r"\1self._records.append(\2)",
            new_text,
            count=1,
        )
        new_text = re.sub(
            r"(\s+)self\._records\.remove\((\w+)\)\s*\n\s+self\._audit\.append\(\{\"action\": \"DELETE\".*?\}\)",
            r"\1self._records.remove(\2)",
            new_text,
            count=1,
        )
        new_text = re.sub(
            r"(\s+)self\._audit\.append\(\{\"action\": \"UPDATE\".*?\}\)",
            r"\1self._records.persist_update(rec)",
            new_text,
            count=1,
        )
        new_text = new_text.replace(
            "len(self._audit)", "len(self._records.audit_log())"
        )
        new_text = new_text.replace("list(self._audit)", "self._records.audit_log()")

    new_text = new_text.replace("list(self._records)", "self._records.list_all()")
    new_text = re.sub(
        r"for (\w+) in self\._records:",
        r"for \1 in self._records.list_all():",
        new_text,
    )
    new_text = re.sub(
        r"return next\(\(r for r in self\._records if r\.(\w+) == (\w+)\), None\)",
        r"return self._records.get_by_id(\2)",
        new_text,
    )

    if not dry_run:
        path.write_text(new_text, encoding="utf-8")
    return True


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    upgraded = 0
    skipped = 0
    for path in sorted(SERVICES.glob("*.py")):
        if path.name.startswith("_") or path.name in ("scaffold_persistence.py",):
            continue
        preview = path.read_text(encoding="utf-8", errors="replace")[:800]
        if (
            "Production-grade" not in preview
            and "_r" not in path.name
            and "portal" not in path.name
            and "dashboard" not in path.name
            and "self._items" not in preview
            and "self._records" not in preview
        ):
            continue
        try:
            if upgrade_portal_scaffold(path, dry_run=dry_run):
                upgraded += 1
            elif upgrade_dict_scaffold(path, dry_run=dry_run):
                upgraded += 1
            else:
                skipped += 1
        except Exception as exc:
            print(f"WARN {path.name}: {exc}", file=sys.stderr)
            skipped += 1
    print(f"Upgraded: {upgraded}, skipped: {skipped}, dry_run={dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Upgrade in-memory scaffold services to PostgreSQL-backed persistence."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "korenet_infrastructure" / "services"

IMPORT_LINE = (
    "from korenet_infrastructure.services.scaffold_persistence import "
    "ScaffoldPersistedDict, ScaffoldPersistedRecords\n"
)


def service_name_from_path(path: Path) -> str:
    return path.stem


def infer_service_class(text: str) -> str | None:
    candidates: list[str] = []
    for match in re.finditer(r"^class (\w+):", text, re.MULTILINE):
        name = match.group(1)
        if name.endswith("Item") or "Record" in name:
            continue
        candidates.append(name)
    return candidates[-1] if candidates else None


def infer_record_class(text: str) -> str | None:
    for match in re.finditer(r"^class (\w+):", text, re.MULTILINE):
        name = match.group(1)
        if name.endswith("Item") or "Record" in name:
            return name
    match = re.search(r"^@dataclass\s*\nclass (\w+)", text, re.MULTILINE)
    return match.group(1) if match else None


def _ensure_import(text: str) -> str:
    if IMPORT_LINE.strip() in text:
        return text
    if "from __future__ import annotations" in text:
        return text.replace(
            "from __future__ import annotations\n",
            "from __future__ import annotations\n" + IMPORT_LINE,
            1,
        )
    insert_at = text.find("\n\n", text.find('"""', text.find('"""') + 3) + 3)
    if insert_at == -1:
        insert_at = (
            text.find("\nfrom ") if "from " in text[:200] else text.find("\nimport ")
        )
    if insert_at == -1:
        insert_at = 0
    return text[:insert_at] + "\n" + IMPORT_LINE + text[insert_at:]


def _fix_import_order(text: str) -> str:
    """Ensure __future__ import precedes scaffold persistence import."""
    if "from __future__ import annotations" not in text:
        return text
    if text.find("from __future__ import annotations") < text.find(IMPORT_LINE.strip()):
        return text
    text = text.replace(IMPORT_LINE, "")
    return _ensure_import(text)


def upgrade_dict_scaffold(path: Path, dry_run: bool = False) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    if "ScaffoldPersistedDict" in text:
        return False
    if not re.search(r"self\._items\s*(?::[^=]+)?=\s*\{\}", text):
        return False

    record_cls = infer_record_class(text)
    if not record_cls:
        return False

    svc = service_name_from_path(path)
    id_field = "item_id" if "item_id" in text else "record_id"
    text = _ensure_import(text)

    line_pattern = re.compile(
        rf"(\s+)self\._items(?:: Dict\[str, {re.escape(record_cls)}\])? = \{{\}}\s*$",
        re.MULTILINE,
    )
    replacement = rf"\1self._items = ScaffoldPersistedDict('{svc}', {record_cls}, id_field='{id_field}')"
    new_text, count = line_pattern.subn(replacement, text, count=1)
    if count == 0:
        line_pattern2 = re.compile(
            r"(\s+)self\._items(?::[^=]+)? = \{\}\s*$", re.MULTILINE
        )
        new_text, count = line_pattern2.subn(replacement, text, count=1)
    if count == 0:
        return False

    if not dry_run:
        path.write_text(new_text, encoding="utf-8")
    return True


def upgrade_portal_scaffold(path: Path, dry_run: bool = False) -> bool:
    text = path.read_text(encoding="utf-8", errors="replace")
    if "ScaffoldPersistedRecords" in text:
        return False
    if not re.search(r"self\._records\s*(?::[^=]+)?=\s*\[\]", text):
        return False

    record_cls = infer_record_class(text)
    if not record_cls:
        return False

    svc = service_name_from_path(path)
    id_field = "record_id" if "record_id" in text else "item_id"
    text = _ensure_import(text)

    line_pattern = re.compile(
        rf"(\s+)self\._records(?:: List\[{re.escape(record_cls)}\])? = \[\]\s*$",
        re.MULTILINE,
    )
    replacement = rf"\1self._records = ScaffoldPersistedRecords('{svc}', {record_cls}, id_field='{id_field}')"
    new_text, count = line_pattern.subn(replacement, text, count=1)
    if count == 0:
        line_pattern2 = re.compile(
            r"(\s+)self\._records(?::[^=]+)? = \[\]\s*$", re.MULTILINE
        )
        new_text, count = line_pattern2.subn(replacement, text, count=1)
    if count == 0:
        return False

    if "self._audit" in new_text:
        new_text = re.sub(
            r"\s+self\._audit: List\[Dict\[str, Any\]\] = \[\]",
            "",
            new_text,
            count=1,
        )
        new_text = re.sub(
            r"(\s+)self\._records\.append\((\w+)\)\s*\n\s+self\._audit\.append\(\{\"action\": \"CREATE\".*?\}\)",
            r"\1self._records.append(\2)",
            new_text,
            count=1,
        )
        new_text = re.sub(
            r"(\s+)self\._records\.remove\((\w+)\)\s*\n\s+self\._audit\.append\(\{\"action\": \"DELETE\".*?\}\)",
            r"\1self._records.remove(\2)",
            new_text,
            count=1,
        )
        new_text = re.sub(
            r"(\s+)self\._audit\.append\(\{\"action\": \"UPDATE\".*?\}\)",
            r"\1self._records.persist_update(rec)",
            new_text,
            count=1,
        )
        new_text = new_text.replace(
            "len(self._audit)", "len(self._records.audit_log())"
        )
        new_text = new_text.replace("list(self._audit)", "self._records.audit_log()")

    new_text = new_text.replace("list(self._records)", "self._records.list_all()")
    new_text = re.sub(
        r"for (\w+) in self\._records:",
        r"for \1 in self._records.list_all():",
        new_text,
    )
    new_text = re.sub(
        r"return next\(\(r for r in self\._records if r\.(\w+) == (\w+)\), None\)",
        r"return self._records.get_by_id(\2)",
        new_text,
    )

    if not dry_run:
        path.write_text(new_text, encoding="utf-8")
    return True


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    upgraded = 0
    skipped = 0
    for path in sorted(SERVICES.glob("*.py")):
        if path.name.startswith("_") or path.name in ("scaffold_persistence.py",):
            continue
        preview = path.read_text(encoding="utf-8", errors="replace")[:800]
        if (
            "Production-grade" not in preview
            and "_r" not in path.name
            and "portal" not in path.name
            and "dashboard" not in path.name
            and "self._items" not in preview
            and "self._records" not in preview
        ):
            continue
        try:
            if upgrade_portal_scaffold(path, dry_run=dry_run):
                upgraded += 1
            elif upgrade_dict_scaffold(path, dry_run=dry_run):
                upgraded += 1
            else:
                skipped += 1
        except Exception as exc:
            print(f"WARN {path.name}: {exc}", file=sys.stderr)
            skipped += 1
    print(f"Upgraded: {upgraded}, skipped: {skipped}, dry_run={dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
