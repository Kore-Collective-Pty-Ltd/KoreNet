#!/usr/bin/env python3
"""
Fix: wrap all un-gated gRPC override methods with try/catch(RpcException) fail-gate.
Reads each file, finds override methods without try/catch, rewrites them with wrapping.
Skips auto-generated files and methods that already have try blocks.
"""
import os, re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")

SKIP_PATTERNS = ["Generated", "archive", ".g.cs", "Grpc.cs", "GrpcClient", "GrpcChannel"]
GENERATED_FILES = {
    "Watchdog.Module/Services/WatchdogGrpcService.cs",
    "UCC.Module/Services/UCCGrpcService.cs",
    "UFG.Module/Services/UFGGrpcService.cs",
    "KorePulse.Module/Services/KorePulseGrpcService.cs",
    "KoreAudit.Module/Services/KoreAuditGrpcService.cs",
    "KoreGlobal.Module/Services/KoreGlobalGrpcService.cs",
    "KoreOrch.Module/Services/KoreOrchGrpcService.cs",
    "KoreQuantum.Module/Services/KoreQuantumGrpcService.cs",
    "Common.Fabric/Services/SovereignAssetRegistryGrpcService.cs",
    "Common.Fabric/Services/KoreDnaIdentityGrpcService.cs",
    "Common.Fabric/Services/AlphaOmegaMirrorSyncGrpcService.cs",
    "Fabric.Data/Services/PayLockXVaultGrpcService.cs",
    "Fabric.Data/Services/KoreOneCardIssuanceGrpcService.cs",
    "KoreSettlement.Module/Services/PostPaymentReportGrpcService.cs",
    "symbolic/rollback/RollbackGrpcService.cs",
    "Common.Fabric/Genesis/GenesisGrpcServices.cs",
    "Common.Fabric/ALIE/AlieV1GrpcServices.cs",
}


def find_matching_brace_end(text: str, start: int) -> int:
    """Given index of '{', return index of matching '}'."""
    depth = 0
    i = start
    in_string = False
    string_char = None
    in_verbatim = False
    in_line_comment = False
    in_block_comment = False

    while i < len(text):
        c = text[i]

        # Line comment
        if not in_string and not in_block_comment and c == '/' and i + 1 < len(text) and text[i+1] == '/':
            in_line_comment = True
            i += 2
            continue
        if in_line_comment:
            if c == '\n':
                in_line_comment = False
            i += 1
            continue

        # Block comment
        if not in_string and not in_line_comment and c == '/' and i + 1 < len(text) and text[i+1] == '*':
            in_block_comment = True
            i += 2
            continue
        if in_block_comment:
            if c == '*' and i + 1 < len(text) and text[i+1] == '/':
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        # Verbatim string
        if not in_string and c == '@' and i + 1 < len(text) and text[i+1] == '"':
            in_verbatim = True
            in_string = True
            string_char = '"'
            i += 2
            continue

        # String / char literals
        if not in_string and (c == '"' or c == '\''):
            in_string = True
            string_char = c
            i += 1
            continue
        if in_string:
            if in_verbatim and c == '"':
                if i + 1 < len(text) and text[i+1] == '"':
                    i += 2  # escaped ""
                    continue
                else:
                    in_string = False
                    in_verbatim = False
                    i += 1
                    continue
            if not in_verbatim and c == '\\':
                i += 2  # skip escaped char
                continue
            if not in_verbatim and c == string_char:
                in_string = False
                i += 1
                continue
            i += 1
            continue

        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def get_indent(text: str, method_start: int) -> str:
    """Get indentation of the line containing method_start."""
    line_start = text.rfind('\n', 0, method_start) + 1
    indent = ""
    i = line_start
    while i < len(text) and text[i] in (' ', '\t'):
        indent += text[i]
        i += 1
    return indent


def wrap_method_with_failgate(method_body: str, method_name: str, body_indent: str) -> str:
    """Return the method body rewritten with try/catch fail-gate."""
    bi = body_indent  # e.g. "        " (8 spaces)
    inner = bi + "    "  # +4 for try body

    # Indent each line of existing body by 4 extra spaces
    lines = method_body.splitlines(keepends=True)
    indented_lines = []
    for line in lines:
        if line.strip() == "":
            indented_lines.append(line)
        else:
            indented_lines.append("    " + line)
    indented = "".join(indented_lines)

    return (
        f"\n{bi}    try\n"
        f"{bi}    {{\n"
        f"{indented}"
        f"{bi}    }}\n"
        f"{bi}    catch (RpcException) {{ throw; }}\n"
        f"{bi}    catch (Exception ex)\n"
        f"{bi}    {{\n"
        f"{bi}        _logger?.LogError(ex, \"{method_name} failed\");\n"
        f"{bi}        throw new RpcException(new Status(StatusCode.Internal, $\"{method_name} failed: {{ex.Message}}\"));\n"
        f"{bi}    }}"
    )


def process_file(path: Path) -> int:
    """Process a single file. Returns number of methods wrapped."""
    text = path.read_text(encoding="utf-8")
    original = text

    # Find all override async methods
    method_pattern = re.compile(
        r'(public\s+override\s+async\s+Task(?:<[^>]+>)?\s+(\w+)\s*\([^)]*\)\s*(?:\n\s*)?\{)',
        re.MULTILINE
    )

    replacements = []
    for m in method_pattern.finditer(text):
        method_sig_end = m.end() - 1  # position of opening '{'
        method_name = m.group(2)

        # Find matching closing brace
        body_start = method_sig_end  # position of '{'
        body_end = find_matching_brace_end(text, body_start)
        if body_end == -1:
            continue

        # Extract body content (between { and })
        body_content = text[body_start+1:body_end]  # content between { }

        # Skip if already has try/catch
        if re.search(r'\btry\s*\{', body_content) or "catch (RpcException)" in body_content:
            continue

        # Skip if body is trivially empty or just whitespace
        if not body_content.strip():
            continue

        # Get indentation for body
        indent = get_indent(text, m.start())

        # Build replacement
        wrapped = wrap_method_with_failgate(body_content, method_name, indent)
        new_method = text[m.start():body_start+1] + wrapped + "\n" + indent + "}"

        replacements.append((m.start(), body_end + 1, new_method))

    if not replacements:
        return 0

    # Apply replacements in reverse order
    replacements.sort(key=lambda r: r[0], reverse=True)
    for start, end, new_text in replacements:
        text = text[:start] + new_text + text[end:]

    # Ensure using Grpc.Core is present
    if "StatusCode.Internal" in text and "using Grpc.Core;" not in text:
        # Add after last existing using
        last_using = text.rfind("using ")
        if last_using != -1:
            end_of_line = text.find("\n", last_using) + 1
            text = text[:end_of_line] + "using Grpc.Core;\n" + text[end_of_line:]

    if text != original:
        path.write_text(text, encoding="utf-8")
        return len(replacements)
    return 0


# ─── Main ─────────────────────────────────────────────────────────────────────

print("=== Applying fail-gate wrapping to pre-existing gRPC services ===")
print()

gen_resolved = {(ROOT / Path(f.replace("/", os.sep))).resolve() for f in GENERATED_FILES}

total_fixed = 0
total_files_fixed = 0

for cs_file in sorted(ROOT.rglob("*.cs")):
    # Skip generated and irrelevant files
    path_str = str(cs_file)
    skip = False
    for pat in SKIP_PATTERNS:
        if pat in path_str:
            skip = True
            break
    if skip:
        continue
    if cs_file.resolve() in gen_resolved:
        continue

    text = cs_file.read_text(encoding="utf-8", errors="ignore")
    # Only process files with gRPC override methods
    if "override" not in text or "ServerCallContext" not in text:
        continue
    if "RpcException" in text and ("catch (RpcException)" in text or "catch(RpcException)" in text):
        # Already has fail-gates — count how many are still missing
        missing = len(re.findall(r'public\s+override\s+async\s+Task(?:<[^>]+>)?\s+\w+\s*\(', text))
        covered = len(re.findall(r'catch\s*\(\s*RpcException\s*\)', text))
        if covered >= missing:
            continue

    count = process_file(cs_file)
    if count > 0:
        rel = cs_file.relative_to(ROOT)
        print(f"  FIXED {count} method(s): {rel}")
        total_fixed += count
        total_files_fixed += 1

print()
print(f"=== Complete: {total_fixed} methods wrapped across {total_files_fixed} files ===")
