"""Repair the remaining syntax-error classes from the estate gap register.

Repair rules (each verified by compile() before any write — a file is only
written when the transformed source compiles):

1. Conflict markers  — `<<<<<<< Updated upstream` / `=======` /
   `>>>>>>> Stashed changes` blocks resolve by keeping the upstream side
   (the stashed side was abandoned work).
2. Orphaned function tail — a module-level block whose contents contain a
   `return` cannot legally live at module level; it is re-indented into the
   nearest preceding `def` (restores the only legal placement).
3. `return X` inside `if __name__ == "__main__":` — converted to
   `sys.exit(X)`; `import sys` is added if absent.
4. Duplicate function argument — the second occurrence is renamed
   `<name>_dup` (arity preserved; the file never compiled, so no caller
   depends on it).

Iterates per file (up to 8 transforms) because nested orphans surface one
error at a time. Everything is logged to estate/remediation_syntax_repair.json.

Usage: python Scripts/repair_syntax_orphans.py [--dry-run]
"""

import json
import os
import re
import sys
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DRY = "--dry-run" in sys.argv


def compiles(src, name):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            compile(src, name, "exec")
            return True, None
        except SyntaxError as exc:
            return False, exc


def indent(s):
    return len(s) - len(s.lstrip())


CONFLICT_OPEN = re.compile(r"^<{7}\s*Updated upstream", re.M)
CONFLICT_MID = re.compile(r"^={7}\s*$", re.M)
CONFLICT_END = re.compile(r"^>{7}\s*Stashed changes")
CONT_KW = re.compile(r"^(except|finally|else|elif\b.*:|case\b.*:)\b")
DEF_RE = re.compile(r"^(\s*)(?:async\s+)?def\s+\w+")


def fix_conflict_markers(text):
    lines = text.split("\n")
    out, i, changed = [], 0, False
    while i < len(lines):
        if CONFLICT_OPEN.match(lines[i]):
            changed = True
            i += 1
            upstream = []
            while i < len(lines) and not CONFLICT_MID.match(lines[i]):
                upstream.append(lines[i]); i += 1
            i += 1  # skip =======
            while i < len(lines) and not CONFLICT_END.match(lines[i]):
                i += 1  # drop stashed side
            i += 1  # skip >>>>>>>
            out.extend(upstream)
        else:
            out.append(lines[i]); i += 1
    return "\n".join(out), changed


def fix_dup_arg(text, lineno):
    """Dedupe duplicate parameter names in a (possibly multi-line) def
    signature. Renames later duplicates to `<name>_dup` so arity and
    positional-call compatibility are preserved."""
    lines = text.split("\n")
    if lineno > len(lines):
        return text, False
    # walk back to the def line — the error line may be inside the params
    def_li = lineno - 1
    while def_li > 0 and not DEF_RE.match(lines[def_li]):
        def_li -= 1
    if not DEF_RE.match(lines[def_li]):
        return text, False
    # locate the opening paren on/after the def line, then walk to its close
    start_li = open_col = None
    depth = 0
    for li in range(def_li, min(def_li + 30, len(lines))):
        for ci, ch in enumerate(lines[li]):
            if ch == "(":
                if start_li is None:
                    start_li, open_col = li, ci
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and start_li is not None:
                    close_li, close_col = li, ci
                    break
        else:
            continue
        break
    else:
        return text, False
    if start_li is None or depth != 0:
        return text, False
    # signature text between the parens
    if close_li == start_li:
        inner = lines[start_li][open_col + 1:close_col]
    else:
        inner = lines[start_li][open_col + 1:] + "\n" + "\n".join(
            lines[start_li + 1:close_li]) + "\n" + lines[close_li][:close_col]
    # split at depth-0 commas (keep bracketed groups intact)
    params, cur, d = [], [], 0
    for ch in inner:
        if ch in "([":
            d += 1
        elif ch in ")]":
            d -= 1
        if ch == "," and d == 0:
            params.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    params.append("".join(cur))
    params = [p.strip() for p in params if p.strip()]
    seen, out, changed = set(), [], False
    for p in params:
        name = p.split(":")[0].split("=")[0].strip().lstrip("*")
        if name in seen and name:
            out.append(p.replace(name, name + "_dup", 1))
            changed = True
        else:
            out.append(p)
            seen.add(name)
    if not changed:
        return text, False
    sig = "(" + ", ".join(out) + ")"
    lines[start_li:close_li + 1] = [
        lines[start_li][:open_col] + sig + lines[close_li][close_col + 1:]]
    return "\n".join(lines), True


def fix_main_guard_return(text, lineno):
    lines = text.split("\n")
    line = lines[lineno - 1]
    m = re.match(r"^(\s*)return\b(.*)$", line)
    if not m:
        return text, False
    lines[lineno - 1] = f"{m.group(1)}sys.exit({m.group(2).strip() or '0'})"
    body = "\n".join(lines)
    if "sys.exit" in body and not re.search(r"^\s*import sys\b|^\s*from\s+sys\b",
                                          body, re.M):
        # insert after the last top-level import
        for j in range(len(lines) - 1, -1, -1):
            if re.match(r"^(import|from)\s", lines[j]):
                lines.insert(j + 1, "import sys")
                break
        else:
            lines.insert(0, "import sys")
    return "\n".join(lines), True


def _enclosing_opener(lines, before_idx, ind_limit):
    """Nearest line above before_idx with indent < ind_limit ending ':'."""
    for j in range(before_idx - 1, -1, -1):
        l = lines[j]
        if not l.strip():
            continue
        if indent(l) < ind_limit and l.rstrip().endswith(":"):
            return j
        if indent(l) == 0 and not l.rstrip().endswith(":"):
            return None  # module-level statement — nothing encloses this
    return None


def _block_end(lines, opener):
    """End index (exclusive) of the compound statement opened at `opener`.
    Paired clauses at the same indent (except/finally/else/elif/case) are
    part of the statement and move with it."""
    op_ind = indent(lines[opener])
    end = opener + 1
    while end < len(lines):
        l = lines[end]
        if l.strip() and indent(l) < op_ind:
            break
        if l.strip() and indent(l) == op_ind and not CONT_KW.match(l.strip()):
            break
        end += 1
    return end


def _nearest_def_body_indent(lines, before_idx):
    """(def_indent, body_indent) of the nearest def above before_idx."""
    for j in range(before_idx - 1, -1, -1):
        m = DEF_RE.match(lines[j])
        if m:
            dind = len(m.group(1))
            for k in range(j + 1, len(lines)):
                if lines[k].strip():
                    return dind, indent(lines[k]) if indent(lines[k]) > dind \
                        else dind + 4
            return dind, dind + 4
    return None, None


STRAY_STOP = re.compile(
    r"^(?:async\s+def\b|def\b|class\b|@|if\s+__name__|import\b|from\b|#)")
TERM_RE = re.compile(
    r"^\s*(?:raise\b|return\b|break\b|continue\b|yield\b"
    r"|sys\.exit|os\._exit|exit\()")


def _shift_region(lines, start, end, shift, root_rel):
    """Shift lines[start:end] by `shift` columns. Then repair captured
    tails: if the compound at `root_rel` (index within the block) has an
    unconditional terminator (raise/return/break/continue/sys.exit) at
    its first body level and code follows at that level, that tail was
    captured by the dedent — eject it back to the function's body level."""
    block = [" " * shift + l if l.strip() else l
             for l in lines[start:end]]
    lvl = indent(block[root_rel]) + 4  # first body level of the compound
    floor = lvl - 4                    # compound opener level after shift
    i = root_rel + 1
    while i < len(block):
        l = block[i]
        if l.strip() and indent(l) == lvl and TERM_RE.match(l):
            j = i + 1
            while j < len(block):
                ll = block[j]
                if ll.strip() and indent(ll) <= floor:
                    break
                if ll.strip() and ll.startswith("    "):
                    block[j] = ll[4:]
                j += 1
            break
        i += 1
    return lines[:start] + block + lines[end:], True


def _reattach_block(lines, root, bound_idx=0):
    """Shift the whole compound statement at `root` one level deeper, into
    the body of the nearest preceding def. Also pulls in contiguous
    same-indent 'stray' statements directly above the root — dedented
    function-body lines that ended the def early — but only when the stray
    group is directly adjacent to that def's body (the line above the group
    sits inside the def). bound_idx: lowest line index strays may reach."""
    rind = indent(lines[root])
    dind, dbi = _nearest_def_body_indent(lines, root)
    if dind is None:
        return lines, False
    shift = dbi - rind
    if shift <= 0:
        return lines, False
    start = root
    while start - 1 >= bound_idx:
        l = lines[start - 1]
        s = l.strip()
        if not s or indent(l) != rind or s.endswith(":") \
                or STRAY_STOP.match(s):
            break
        start -= 1
    # pull the stray group only if it sits directly under the def body
    # (allow blank lines between the def's last line and the strays)
    if start < root:
        k = start - 1
        while k >= bound_idx and not lines[k].strip():
            k -= 1
        if k < bound_idx or indent(lines[k]) <= dind:
            start = root
    return _shift_region(lines, start, _block_end(lines, root), shift,
                         root - start)


def fix_orphan_reattach(text, lineno):
    """Walk the opener chain enclosing the error line to find the orphan
    root — the outermost col-0 compound statement that isn't a def/class —
    and re-indent it into the function it was dedented out of."""
    lines = text.split("\n")
    if lineno > len(lines):
        return text, False
    # build opener chain from the error line outward
    chain = []
    idx, ind = lineno - 1, indent(lines[lineno - 1])
    while True:
        op = _enclosing_opener(lines, idx, ind)
        if op is None:
            break
        chain.append(op)
        idx, ind = op, indent(lines[op])
    if not chain:
        return text, False
    top = chain[-1]
    topline = lines[top].strip()
    if re.match(r"class\s", topline):
        # orphan sits in class body: attach the class-level element (the
        # chain element directly under the class) into the nearest method
        if len(chain) < 2:
            return text, False
        root = chain[-2]
        # must have a method def above the orphan inside the class
        m = None
        for j in range(root - 1, top, -1):
            if DEF_RE.match(lines[j]) and indent(lines[j]) == indent(lines[root]):
                m = j
        if m is None:
            return text, False
        new_lines, ok = _reattach_block(lines, root, bound_idx=top + 1)
        return "\n".join(new_lines), ok
    if re.match(r"(?:async\s+)?def\s", topline):
        return text, False  # return inside a def can't produce this error
    # root = the module-level orphan opener (if/try/for/while/with/else/except)
    new_lines, ok = _reattach_block(lines, top)
    return "\n".join(new_lines), ok


def repair(path):
    full = os.path.join(ROOT, path)
    try:
        raw = open(full, "rb").read()
        text = raw.decode("utf-8-sig", errors="replace")
    except OSError:
        return path, ["unreadable"]
    applied = []
    for _ in range(8):
        ok, exc = compiles(text, path)
        if ok:
            break
        msg = getattr(exc, "msg", str(exc))
        ln = getattr(exc, "lineno", 0) or 0
        if CONFLICT_OPEN.search(text) or CONFLICT_MID.search(text):
            text, ch = fix_conflict_markers(text)
            applied.append("conflict-resolve" if ch else "conflict-none")
        elif "duplicate argument" in msg:
            text, ch = fix_dup_arg(text, ln)
            applied.append("dup-arg-rename" if ch else "dup-arg-none")
        elif "'return' outside function" in msg:
            # is the enclosing opener the __main__ guard?
            lines = text.split("\n")
            is_guard_return = False
            for j in range(ln - 1, -1, -1):
                l = lines[j]
                if not l.strip():
                    continue
                if re.match(r"^if __name__", l):
                    is_guard_return = True
                if indent(l) == 0:
                    break
            if is_guard_return:
                text, ch = fix_main_guard_return(text, ln)
                applied.append("main-guard-sys-exit" if ch else "guard-none")
            else:
                text, ch = fix_orphan_reattach(text, ln)
                applied.append("orphan-reattach" if ch else "orphan-none")
        elif msg in ("unexpected indent", "expected an indented block",
                     "unindent does not match any outer indentation level"):
            # the error line itself is a dangling opener/statement —
            # reattach its block into the nearest preceding def
            lines = text.split("\n")
            if ln <= len(lines):
                new_lines, ch = _reattach_block(lines, ln - 1)
                text = "\n".join(new_lines)
                applied.append("dangling-reattach" if ch else "dangling-none")
            else:
                ch = False
                applied.append("dangling-none")
        else:
            applied.append(f"unhandled:{msg}@{ln}")
            break
        if not ch:
            break  # fixer could not apply — no progress, stop iterating
    ok, exc = compiles(text, path)
    if ok:
        if text.encode("utf-8") != raw and not DRY:
            with open(full, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        return path, applied + (["repaired-dryrun"] if DRY else ["repaired"])
    return path, applied + [f"unresolved:{getattr(exc, 'msg', exc)}@{getattr(exc, 'lineno', 0)}"]


def main():
    gaps = json.load(open(os.path.join(ROOT, "estate", "estate_gap_register.json")))
    targets = sorted({
        d["file"]
        for i in gaps["items"] if i["gap"] == "syntax-error"
        for d in i.get("detail", [])
    })
    print(f"targets: {len(targets)} (dry-run={DRY})")
    results = {}
    with ThreadPoolExecutor(max_workers=50) as pool:
        for path, steps in pool.map(repair, targets):
            results[path] = steps
    counts = Counter(s[-1].split(":")[0] for s in results.values())
    print(json.dumps(dict(counts), indent=1))
    unresolved = {k: v for k, v in results.items()
                  if v[-1].startswith("unresolved")}
    for k, v in list(unresolved.items())[:12]:
        print("  unresolved:", k, "->", v)
    out = os.path.join(ROOT, "estate", "remediation_syntax_repair.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"dryRun": DRY, "targets": len(targets),
                   "results": results}, f, indent=1)
    print("report:", out)


if __name__ == "__main__":
    main()
