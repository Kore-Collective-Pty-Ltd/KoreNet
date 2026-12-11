#!/usr/bin/env python3
"""Codemod: rewrite EF `UseNpgsql(expr[, v => body])` call sites to the
provider-selectable `KoreDb.UseKoreDb` extension.

Shapes handled:
  X.UseNpgsql(EXPR);                    -> X.UseKoreDb(EXPR, cfg[, csName: "n"]);
  X.UseNpgsql(EXPR, v => BODY);         -> X.UseKoreDb(EXPR, cfg, npgsql: v => BODY, sqlserver: v => BODY);

`csName` is extracted when EXPR contains GetConnectionString("name").
`cfg` expression is chosen per file: builder.Configuration > configuration > cfg > omitted.
Adds `using Common.Fabric.Persistence;` when missing.
Writes a CSV report to Scripts/_useprovider_report.csv.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNetFinal\KoreNet")
EXCLUDE_DIRS = {
    "bin",
    "obj",
    ".git",
    ".tmp-buildctx",
    ".buildctx-executor",
    ".buildctx",
    "korenet-fresh",
    ".acr",
    "node_modules",
    ".vs",
}
SKIP_FILES = {"KoreDb.cs"}

LAMBDA_RE = re.compile(r"^\s*([A-Za-z_]\w*)\s*=>")
CONNNAME_RE = re.compile(r'GetConnectionString\("([^"]+)"\)')


def iter_cs_files():
    for p in ROOT.rglob("*.cs"):
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name in SKIP_FILES:
            continue
        yield p


def find_matching_paren(text, open_idx):
    depth = 0
    i = open_idx
    in_str = None
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == in_str:
                in_str = None
            i += 1
            continue
        if c in ('"', "'"):
            in_str = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def split_top_args(argstr):
    args, depth, start, in_str = [], 0, 0, None
    i = 0
    while i < len(argstr):
        c = argstr[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == in_str:
                in_str = None
        elif c in ('"', "'"):
            in_str = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            args.append(argstr[start:i])
            start = i + 1
        i += 1
    tail = argstr[start:]
    if tail.strip():
        args.append(tail)
    return args


def cfg_expr_for(text):
    if "builder.Configuration" in text:
        return "builder.Configuration"
    if re.search(r"\bconfiguration\b", text):
        return "configuration"
    if re.search(r"\bcfg\b", text):
        return "cfg"
    return None


def rewrite(text):
    out = []
    i = 0
    changed = 0
    cfg = None
    while True:
        j = text.find("UseNpgsql(", i)
        if j < 0:
            out.append(text[i:])
            break
        open_idx = j + len("UseNpgsql")  # position of '('
        # skip if already inside UseKoreDb or prefixed by UseNpgsqlOptions etc.
        close_idx = find_matching_paren(text, open_idx)
        if close_idx < 0:
            out.append(text[i:])
            break
        args = split_top_args(text[open_idx + 1 : close_idx])
        if not args:
            out.append(text[i : close_idx + 1])
            i = close_idx + 1
            continue
        pg_expr = args[0].strip()
        if cfg is None:
            cfg = cfg_expr_for(text)
        pieces = [pg_expr]
        if cfg:
            pieces.append(cfg)
        m = CONNNAME_RE.search(pg_expr)
        if m:
            pieces.append(f'csName: "{m.group(1)}"')
        if len(args) >= 2:
            lm = LAMBDA_RE.match(args[1])
            if lm:
                lam = args[1].strip()
                pieces.append(f"npgsql: {lam}")
                pieces.append(f"sqlserver: {lam}")
            else:
                # complex second arg — leave untouched, flag
                out.append(text[i : close_idx + 1])
                i = close_idx + 1
                continue
        out.append(text[i:j])
        out.append("UseKoreDb(" + ", ".join(pieces) + ")")
        i = close_idx + 1
        changed += 1
    return "".join(out), changed


def ensure_using(text):
    if "using Common.Fabric.Persistence;" in text:
        return text
    if "namespace Common.Fabric.Persistence" in text:
        return text
    lines = text.split("\n")
    last_using = -1
    for idx, ln in enumerate(lines):
        if ln.startswith("using ") or ln.startswith("global using "):
            last_using = idx
    if last_using >= 0:
        lines.insert(last_using + 1, "using Common.Fabric.Persistence;")
        return "\n".join(lines)
    return "using Common.Fabric.Persistence;\n" + text


def main():
    report = []
    for p in sorted(iter_cs_files()):
        src = p.read_text(encoding="utf-8", errors="replace")
        if "UseNpgsql(" not in src:
            continue
        new, n = rewrite(src)
        if n == 0:
            report.append((str(p.relative_to(ROOT)), 0, "unparsed"))
            continue
        new = ensure_using(new)
        p.write_text(new, encoding="utf-8")
        report.append((str(p.relative_to(ROOT)), n, "rewritten"))
        print(f"{n:2d}  {p.relative_to(ROOT)}")
    with open(
        ROOT / "Scripts" / "_useprovider_report.csv", "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["file", "sites", "status"])
        w.writerows(report)
    print(
        f"\nTotal rewritten sites: {sum(r[1] for r in report)} in {sum(1 for r in report if r[1])} files"
    )


if __name__ == "__main__":
    main()
