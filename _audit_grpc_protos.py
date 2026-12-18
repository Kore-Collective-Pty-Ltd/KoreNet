#!/usr/bin/env python3
"""
Comprehensive gRPC proto audit.
Finds: missing implementations, stubs, fallbacks, hardcoding, in-memory storage,
missing fail-gates, and proto services with no implementations.
"""
import os, re, json, subprocess
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")
STUB_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"

# ============================================================
# 1. Collect all proto files and their declared services
# ============================================================
proto_services = {}  # proto_file -> list of service names
proto_methods = {}   # "ServiceName.MethodName" -> proto_file

for proto in ROOT.rglob("*.proto"):
    if "archive" in str(proto) or "Generated" in str(proto):
        continue
    text = proto.read_text(encoding="utf-8", errors="replace")
    services_in_file = re.findall(r'service\s+(\w+)\s*\{', text)
    if services_in_file:
        proto_services[str(proto.relative_to(ROOT))] = services_in_file
        for svc in services_in_file:
            # find all rpc methods in this service
            # crude but effective
            svc_block = re.search(rf'service\s+{re.escape(svc)}\s*\{{(.*?)\}}', text, re.DOTALL)
            if svc_block:
                methods = re.findall(r'rpc\s+(\w+)\s*\(', svc_block.group(1))
                for m in methods:
                    proto_methods[f"{svc}.{m}"] = str(proto.relative_to(ROOT))

print(f"=== Proto Audit ===")
print(f"Total protos (non-archive): {len(proto_services)}")
print(f"Total services declared: {sum(len(v) for v in proto_services.values())}")
print(f"Total RPC methods declared: {len(proto_methods)}")
print()

# ============================================================
# 2. Find all gRPC service implementation files
# ============================================================
grpc_impl_files = []
for cs in ROOT.rglob("*.cs"):
    if "archive" in str(cs) or "Generated" in str(cs) or "Test" in str(cs):
        continue
    text = cs.read_text(encoding="utf-8", errors="replace")
    # Check if file extends a gRPC Base class
    if re.search(r':\s*\w+(?:\.\w+)*Base\b', text) and 'using Grpc.Core' in text:
        grpc_impl_files.append((cs, text))

print(f"gRPC service implementation files found: {len(grpc_impl_files)}")
print()

# ============================================================
# 3. Audit each implementation file for violations
# ============================================================
violations = []

VIOLATION_PATTERNS = [
    # Category, regex pattern, severity
    ("STUB_OVERRIDE",     r'throw new RpcException.*Unimplemented',  "CRITICAL"),
    ("NOT_IMPLEMENTED",   r'throw new NotImplementedException',       "CRITICAL"),
    ("EMPTY_RETURN",      r'return Task\.FromResult\(new \w+\(\)\)',  "HIGH"),
    ("IN_MEMORY_DICT",    r'private\s+(static\s+)?(readonly\s+)?Dictionary<', "HIGH"),
    ("IN_MEMORY_LIST",    r'private\s+(static\s+)?(readonly\s+)?List<(?!string)',  "HIGH"),
    ("HARDCODED_LOCALHOST",r'localhost:\d+|127\.0\.0\.1:\d+',        "HIGH"),
    ("HARDCODED_SECRET",  r'"(?:password|secret|key|token)"\s*[:=]\s*"[^"]{4,}"',  "MEDIUM"),
    ("TODO_COMMENT",      r'//\s*TODO|//\s*FIXME|//\s*HACK',        "MEDIUM"),
    ("NULL_RETURN",       r'return null;',                           "MEDIUM"),
    ("EMPTY_CATCH",       r'catch\s*\(.*\)\s*\{\s*\}|catch\s*\(.*\)\s*\{\s*//[^\n]*\n\s*\}', "HIGH"),
    ("SWALLOW_EXCEPTION", r'catch\s*\([^)]*\)\s*\{\s*(?:\/\/[^\n]*)?\s*\}', "HIGH"),
    ("HARDCODED_CONNSTR",  r'"(?:Server|Data Source|Host)=[^"]{5,}"', "HIGH"),
    ("FALLBACK_VALUE",    r'\/\/\s*[Ff]allback|fallbackValue|fallback_value|defaultFallback', "MEDIUM"),
]

for (cs_path, text) in grpc_impl_files:
    file_violations = []
    lines = text.splitlines()
    for cat, pattern, severity in VIOLATION_PATTERNS:
        for i, line in enumerate(lines, 1):
            if re.search(pattern, line, re.IGNORECASE):
                file_violations.append({
                    "line": i,
                    "category": cat,
                    "severity": severity,
                    "content": line.strip()
                })
    if file_violations:
        violations.append({
            "file": str(cs_path.relative_to(ROOT)),
            "violations": file_violations
        })

# Also check non-grpc service files for patterns
print(f"Files with violations: {len(violations)}")
print()

# ============================================================
# 4. Check for proto services with NO implementation
# ============================================================
print("=== Proto services without implementations ===")
implemented_bases = set()
for cs_path, text in grpc_impl_files:
    # Extract base class name
    matches = re.findall(r':\s*(\w+(?:\.\w+)*)Base\b', text)
    for m in matches:
        # Normalize: take last part (e.g. "KoreLedgerService.KoreLedgerServiceBase" -> "KoreLedgerService")
        parts = m.split('.')
        implemented_bases.add(parts[-1])
        if len(parts) > 1:
            implemented_bases.add(parts[-2])  # also add parent namespace

all_declared_services = set()
for protos_list in proto_services.values():
    for svc in protos_list:
        all_declared_services.add(svc)

unimplemented_services = []
for svc in sorted(all_declared_services):
    # Check if any variant of this service name appears in implemented bases
    # gRPC generated base class is typically ServiceNameBase or ServiceNameServiceBase
    found = (
        svc in implemented_bases or
        f"{svc}Service" in implemented_bases or
        f"{svc}Grpc" in implemented_bases or
        svc.replace("Service","") in implemented_bases
    )
    if not found:
        unimplemented_services.append(svc)

print(f"Services declared in protos: {len(all_declared_services)}")
print(f"Unimplemented (no matching GrpcBase class): {len(unimplemented_services)}")
if unimplemented_services:
    for svc in unimplemented_services[:40]:
        # find proto file for context
        proto_file = next((v for k, v in proto_methods.items() if k.startswith(svc + ".")), "?")
        print(f"  [MISSING] {svc} (from {proto_file})")
    if len(unimplemented_services) > 40:
        print(f"  ... and {len(unimplemented_services)-40} more")

print()

# ============================================================
# 5. Print critical violations
# ============================================================
print("=== Critical / High violations in gRPC implementations ===")
critical_count = 0
for v in violations:
    critical_viols = [x for x in v["violations"] if x["severity"] in ("CRITICAL","HIGH")]
    if critical_viols:
        print(f"\n  FILE: {v['file']}")
        for cv in critical_viols[:5]:
            print(f"    [{cv['severity']}] Line {cv['line']} [{cv['category']}]: {cv['content'][:100]}")
        critical_count += len(critical_viols)

print(f"\nTotal CRITICAL/HIGH violations: {critical_count}")

# ============================================================
# 6. Check for missing fail-gates (no argument validation at entry)
# ============================================================
print()
print("=== gRPC methods without fail-gate validation ===")
no_failgate = []
for cs_path, text in grpc_impl_files:
    # Find all public override Task methods (gRPC handlers)
    method_matches = list(re.finditer(
        r'public\s+override\s+(?:async\s+)?Task(?:<[^>]+>)?\s+(\w+)\s*\([^)]+\)',
        text
    ))
    for m in method_matches:
        method_name = m.group(1)
        # Get method body (roughly)
        start = m.end()
        # Find opening brace
        brace_start = text.find('{', start)
        if brace_start < 0:
            continue
        # Get first 300 chars of method body
        body_snippet = text[brace_start:brace_start+400]
        # Check for fail-gate patterns: ArgumentNullException, null check, RpcException, string.IsNullOrEmpty
        has_failgate = bool(re.search(
            r'ArgumentNullException|ArgumentException|if\s*\([^)]*null|'
            r'string\.IsNullOrEmpty|string\.IsNullOrWhite|'
            r'throw new RpcException|_guard\.|_validator\.|Validate\(',
            body_snippet
        ))
        if not has_failgate:
            no_failgate.append(f"{cs_path.relative_to(ROOT)}::{method_name}")

print(f"gRPC methods missing fail-gate validation: {len(no_failgate)}")
for item in no_failgate[:30]:
    print(f"  {item}")
if len(no_failgate) > 30:
    print(f"  ... and {len(no_failgate)-30} more")

print()
print("=== SUMMARY ===")
print(f"Proto files:                   {len(proto_services)}")
print(f"Declared services:             {len(all_declared_services)}")
print(f"gRPC implementation files:     {len(grpc_impl_files)}")
print(f"Unimplemented services:        {len(unimplemented_services)}")
print(f"Files with violations:         {len(violations)}")
print(f"Critical/High violations:      {critical_count}")
print(f"Methods missing fail-gates:    {len(no_failgate)}")

# Write full report
import json
report = {
    "unimplemented_services": unimplemented_services,
    "violations": violations,
    "no_failgate_methods": no_failgate
}
with open("_grpc_audit_report.json", "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2)
print("\nFull report written to _grpc_audit_report.json")
