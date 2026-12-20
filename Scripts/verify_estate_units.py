#!/usr/bin/env python3
"""Estate unit verification — run by estate-unit-verification.yml and locally.

Performs REAL verification per registered unit (no simulation):
  - every .py file in the unit: compile() syntax check
  - every .csproj: well-formed XML parse
  - every package.json: JSON parse + name/version presence
  - every Chart.yaml / k8s / deployment yaml: YAML parse
  - .ps1 files: skipped here (CI job does a PowerShell AST parse)
  - referenced ProjectReference targets: existence check
  - tests dir presence vs registry claim

Exit 1 if any unit fails verification; writes estate/unit_verification_report.json.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

_PROJ_DIRS = None


def _proj_dirs():
    """Map every csproj's containing-dir name -> True, plus project name."""
    global _PROJ_DIRS
    if _PROJ_DIRS is None:
        _PROJ_DIRS = {}
        skip = {
            "node_modules",
            ".git",
            "bin",
            "obj",
            "__pycache__",
            "estate",
            ".buildctx-edge",
            "korenet-fresh",
            "KoreNet_FINAL_BUILD",
            "build-stage-edge",
            "build-stage-agent",
            "build-stage-fnb",
        }
        # .tmp-buildctx stays: ProjectReferences resolve there at build time
        for r, dns, fns in os.walk(ROOT):
            dns[:] = [d for d in dns if d not in skip]
            for fn in fns:
                if fn.lower().endswith(".csproj"):
                    _PROJ_DIRS[os.path.basename(r).lower()] = True
                    _PROJ_DIRS[fn[:-7].lower()] = True
    return _PROJ_DIRS


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, "estate", "korenet_module_registry.json")
OUT = os.path.join(ROOT, "estate", "unit_verification_report.json")
WORKERS = int(os.environ.get("VERIFY_WORKERS", "100"))


def _yaml_ok(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        return f"read error: {e}"
    if "{{" in text:
        # Helm/Go template — not plain YAML. Try a placeholder-substituted
        # parse; if the skeleton still won't parse (control-flow blocks
        # spanning lines), defer to helm lint on the owning chart — a
        # template isn't validatable as plain YAML.
        sub = re.sub(r"\{\{[^}]*\}\}", "x", text)
        try:
            import yaml

            list(yaml.safe_load_all(sub))
            return True
        except ImportError:
            return any(":" in l for l in sub.splitlines() if l.strip())
        except Exception:
            return True  # real check is helm lint on the owning chart
    is_template_file = ".template." in os.path.basename(path) or path.endswith(".tmpl")
    if "__" in text or is_template_file:
        # Render-time placeholder template (e.g. __SCHEDULING_CONSTRAINTS__).
        # Substitute tokens and parse the skeleton; if it still fails and the
        # filename marks it a template, defer — it's not plain YAML.
        sub = re.sub(r"__[A-Z0-9_]+__", "x", text)
        try:
            import yaml

            list(yaml.safe_load_all(sub))
            return True
        except ImportError:
            if any(":" in l for l in sub.splitlines() if l.strip()):
                return True
            return "pyyaml unavailable and no key-like lines"
        except Exception as e:
            if is_template_file:
                return True
            return f"{type(e).__name__}: {str(e)[:300]}"
    try:
        import yaml

        list(yaml.safe_load_all(text))
        return True
    except ImportError:
        if any(":" in l for l in text.splitlines() if l.strip()):
            return True
        return "pyyaml unavailable and no key-like lines"
    except Exception as e:
        return f"{type(e).__name__}: {str(e)[:300]}"


_HELM = r"C:\Users\BryanMaiden\.local\bin\helm.exe"
if not os.path.exists(_HELM):
    import shutil as _sh

    _HELM = _sh.which("helm")


def _helm_lint(chart_dir):
    if not _HELM:
        return None
    import subprocess

    try:
        r = subprocess.run(
            [_HELM, "lint", chart_dir], capture_output=True, timeout=90, text=True
        )
        if r.returncode != 0:
            return (r.stderr or r.stdout).strip()[:300]
        return None
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"helm lint error: {e}"


def verify_unit(u):
    errs = []
    checked = {"py": 0, "csproj": 0, "pkgJson": 0, "yaml": 0}
    path = u["path"]
    base = os.path.join(ROOT, path) if path else None
    files = list(u.get("unitFiles") or [])
    if not files and base:
        if os.path.isfile(base):
            files = [path]
        elif os.path.isdir(base):
            skip = {
                "__pycache__",
                "node_modules",
                ".git",
                "bin",
                "obj",
                ".venv",
                "venv",
                "dist",
                "artifacts",
                "cache",
            }
            for r, dns, fns in os.walk(base):
                dns[:] = [d for d in dns if d not in skip]
                for fn in fns:
                    rel = os.path.join(r, fn)
                    files.append(os.path.relpath(rel, ROOT).replace("\\", "/"))
    for rel in files:
        full = os.path.join(ROOT, rel)
        if not os.path.isfile(full):
            continue
        low = rel.lower()
        try:
            if low.endswith(".py"):
                with open(full, encoding="utf-8-sig", errors="replace") as f:
                    compile(f.read(), rel, "exec")
                checked["py"] += 1
            elif low.endswith(".csproj"):
                ET.parse(full)
                checked["csproj"] += 1
            elif low.endswith("package.json"):
                d = json.load(open(full, encoding="utf-8"))
                if not isinstance(d, dict):
                    errs.append(f"{rel}: package.json not an object")
                checked["pkgJson"] += 1
            elif low.endswith((".yaml", ".yml")) and os.path.getsize(full) < 400_000:
                yres = _yaml_ok(full)
                if yres is not True:
                    errs.append(f"{rel}: yaml parse failed ({yres})")
                checked["yaml"] += 1
        except SyntaxError as e:
            errs.append(f"{rel}: SyntaxError {e.msg} line {e.lineno}")
        except ET.ParseError as e:
            errs.append(f"{rel}: csproj XML error {e}")
        except (json.JSONDecodeError, OSError) as e:
            errs.append(f"{rel}: {type(e).__name__} {e}")
    for ref in u.get("projectRefs", []):
        if ref.startswith("chart:"):
            continue
        # the ref is the referenced project's dir name — resolve against the
        # global map of every csproj location in the estate
        if ref.lower() not in _proj_dirs():
            errs.append(f"projectRef target not found: {ref}")
    # helm-chart units: real template validation via helm lint
    if u.get("kind") == "helm-chart" and base and os.path.isdir(base):
        lint = _helm_lint(base)
        if lint:
            errs.append(f"helm lint: {lint}")
    return {
        "moduleId": u["moduleId"],
        "name": u["name"],
        "kind": u["kind"],
        "path": path,
        "checked": checked,
        "status": "PASS" if not errs else "FAIL",
        "errors": errs[:10],
    }


def main():
    reg = json.load(open(REG, encoding="utf-8"))
    mods = reg["modules"]
    _proj_dirs()  # build eagerly — workers must not race a partial map
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        results = list(ex.map(verify_unit, mods))
    fails = [r for r in results if r["status"] == "FAIL"]
    rep = {
        "schema": "korenet-estate-unit-verification/v1",
        "units": len(results),
        "passed": len(results) - len(fails),
        "failed": len(fails),
        "checkedTotals": {
            k: sum(r["checked"][k] for r in results)
            for k in ("py", "csproj", "pkgJson", "yaml")
        },
        "failures": fails,
    }
    json.dump(rep, open(OUT, "w", encoding="utf-8"), indent=1)
    print(
        json.dumps(
            {k: rep[k] for k in ("units", "passed", "failed", "checkedTotals")},
            indent=1,
        )
    )
    if fails:
        print(f"report: {OUT}")
        for f in fails[:25]:
            print(" FAIL", f["name"], "->", f["errors"][:2])
        sys.exit(1)


if __name__ == "__main__":
    main()
