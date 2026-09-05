import runpy
import traceback

try:
    runpy.run_path(
        "c:/Users/bryan/OneDrive - Kore Collective Pty Ltd/4 ONE 7 CONTENT/Documents 1/GitHub/KoreNet/Scripts/generate_kip_reports.py",
        run_name="__main__",
    )
except Exception:
    traceback.print_exc()
    raise
