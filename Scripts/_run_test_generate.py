import tempfile, shutil, json, os, sys

repo = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, repo)
from scripts.generate_kip_reports import generate_reports


def run():
    tmpdir = tempfile.mkdtemp(prefix="kip_test_")
    print("tmpdir=", tmpdir)
    written = generate_reports(tmpdir, formats=("json", "pdf", "xlsx", "csv"))
    for k, p in written.items():
        print(
            k, os.path.exists(p), os.path.getsize(p) if os.path.exists(p) else None, p
        )
    # inspect json
    with open(written["json"], "r", encoding="utf-8") as f:
        data = json.load(f)
    print("json keys:", list(data.keys()))
    shutil.rmtree(tmpdir)
    print("cleaned up")


if __name__ == "__main__":
    run()
