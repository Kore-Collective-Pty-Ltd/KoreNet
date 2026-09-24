import os
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import fetch_transfer_artifacts as fta


def main():
    trn = os.getenv("TRN", "DB-28091513")
    out_dir = Path(__file__).resolve().parent.parent / "deliverables"
    out_dir.mkdir(parents=True, exist_ok=True)
    res = fta.fetch_transfer_by_trn(trn)
    out_path = out_dir / f"{trn}_lookup_result.json"
    with open(out_path, "w") as f:
        json.dump({"trn": trn, "result": res}, f, indent=2)
    print(str(out_path))


if __name__ == "__main__":
    if not (os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")):
        print("Missing KORENET_PROD_TOKEN/JWT_BEARER", file=sys.stderr)
        sys.exit(2)
    os.environ.setdefault("TLS_IGNORE", "1")
    os.environ.setdefault("TRACKING_ID", "D1872087387637")
    main()
