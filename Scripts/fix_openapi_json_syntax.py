"""Fix malformed korenet-tools-openapi.json (premature paths close + missing components comma)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = str(ROOT / "MSTeamsNotification.Module/TeamsAgentManifests/**/korenet-tools-openapi.json")

BAD_CLOSE = (
    "        }\r\n"
    "      }\r\n"
    "    }\r\n"
    "  },\r\n"
    ",\r\n"
    '    "/api/v1/azure/resources": {'
)
GOOD_CLOSE = (
    "        }\r\n"
    "      }\r\n"
    "    },\r\n"
    '    "/api/v1/azure/resources": {'
)

BAD_CLOSE_LF = (
    "        }\n"
    "      }\n"
    "    }\n"
    "  },\n"
    ",\n"
    '    "/api/v1/azure/resources": {'
)
GOOD_CLOSE_LF = (
    "        }\n"
    "      }\n"
    "    },\n"
    '    "/api/v1/azure/resources": {'
)

BAD_COMPONENTS = "    }\r\n  \"components\": {"
GOOD_COMPONENTS = "    }\r\n  },\r\n  \"components\": {"

BAD_COMPONENTS_LF = "    }\n  \"components\": {"
GOOD_COMPONENTS_LF = "    }\n  },\n  \"components\": {"


def fix_text(text: str) -> str:
    if BAD_CLOSE in text:
        text = text.replace(BAD_CLOSE, GOOD_CLOSE, 1)
    elif BAD_CLOSE_LF in text:
        text = text.replace(BAD_CLOSE_LF, GOOD_CLOSE_LF, 1)
    if BAD_COMPONENTS in text:
        text = text.replace(BAD_COMPONENTS, GOOD_COMPONENTS, 1)
    elif BAD_COMPONENTS_LF in text:
        text = text.replace(BAD_COMPONENTS_LF, GOOD_COMPONENTS_LF, 1)
    return text


def main() -> int:
    fixed = 0
    still_bad: list[str] = []
    for path_str in glob.glob(PATTERN, recursive=True):
        path = Path(path_str)
        original = path.read_text(encoding="utf-8-sig")
        updated = fix_text(original)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
        try:
            json.loads(path.read_text(encoding="utf-8"))
            if updated != original:
                fixed += 1
        except json.JSONDecodeError as exc:
            still_bad.append(f"{path}: {exc}")

    print(f"fixed: {fixed}")
    print(f"still invalid: {len(still_bad)}")
    for item in still_bad[:10]:
        print(item)
    return 1 if still_bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
