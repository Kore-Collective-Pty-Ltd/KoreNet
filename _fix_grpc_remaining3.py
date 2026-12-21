#!/usr/bin/env python3
"""
Fix the 3 remaining gRPC services that have catch-and-return-error pattern instead of throw-as-RpcException.
Handles: VaultGrpcService, OmniversalOrchestratorGrpcService, ReconcileGrpcService
Strategy:
  - Add catch (RpcException) { throw; } before each catch (Exception ...) block
  - Keep existing catch body but also throw RpcException after logging
"""
import re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")

FILES = [
    r"Fabric.Data\Repositories\Services\VaultGrpcService.cs",
    r"KoreOrchestrator.Module\Services\OmniversalOrchestratorGrpcService.cs",
    r"KoreReconcile.Services\Grpc\ReconcileGrpcService.cs",
]

def insert_rpc_exception_catch(text: str) -> tuple[str, int]:
    """
    For every:
        catch (Exception ...)
        {
            ... (no RpcException thrown)
        }
    Add:
        catch (RpcException) { throw; }
    before it, and ensure the body throws RpcException.
    Returns (modified_text, fix_count).
    """
    count = 0
    
    # Find all catch (Exception ...) / catch(Exception ...) blocks
    # that are NOT immediately preceded by catch (RpcException)
    pattern = re.compile(r'(\n\s+)catch\s*\(\s*Exception\s+(\w+)\s*\)\s*\n?\s*\{')
    
    parts = []
    last = 0
    
    for m in pattern.finditer(text):
        # Check if preceded by catch (RpcException)
        preceding = text[max(0, m.start()-200):m.start()]
        if 'catch (RpcException)' in preceding or 'catch(RpcException)' in preceding:
            continue
        
        indent_ws = m.group(1)  # newline + spaces
        indent = indent_ws.lstrip('\n')  # just spaces
        var_name = m.group(2)  # exception variable name (ex, e, etc.)
        
        # Find the catch block body (matched braces)
        brace_pos = m.end() - 1  # position of {
        depth = 1
        j = brace_pos + 1
        while j < len(text) and depth > 0:
            c = text[j]
            if c == '{': depth += 1
            elif c == '}': depth -= 1
            j += 1
        block_end = j
        
        catch_block_body = text[brace_pos:block_end]  # includes { and }
        
        # Check if body already throws RpcException
        if 'throw new RpcException' in catch_block_body:
            continue
        
        # Check if body is just { throw; } (bare rethrow - handled by other script)
        if re.match(r'\{\s*throw\s*;\s*\}', catch_block_body.strip()):
            continue
        
        # Build replacement: insert RpcException catch, then modify original catch
        # to add throw new RpcException at the end
        
        # Find the last statement in the catch body (before closing })
        # Insert throw new RpcException(...) before the closing brace
        inner_body = catch_block_body[1:-1]  # strip outer { }
        # Find last non-whitespace position
        stripped = inner_body.rstrip()
        if stripped.endswith(';') or stripped.endswith('}'):
            # Add throw after last statement
            new_inner = inner_body.rstrip() + (
                f"\n{indent}    throw new RpcException("
                f"new Status(StatusCode.Internal, $\"gRPC call failed: {{{var_name}.Message}}\"));"
                f"\n{indent}"
            )
        else:
            new_inner = inner_body
        
        new_catch_block = "{" + new_inner + "}"
        
        rpc_catch_line = f"{indent_ws}catch (RpcException) {{ throw; }}"
        
        parts.append(text[last:m.start()])
        parts.append(rpc_catch_line)
        parts.append(m.group(1))  # newline + indent before "catch"
        # Reconstruct catch header
        catch_header = m.group(0)[len(m.group(1)):]  # remove leading newline+indent
        parts.append(catch_header.rstrip('{').rstrip() + "\n" + indent + "{")
        parts.append(new_inner)
        parts.append("}")
        last = block_end
        count += 1
    
    parts.append(text[last:])
    return "".join(parts), count


for rel_path in FILES:
    p = ROOT / rel_path
    if not p.exists():
        print(f"MISSING: {rel_path}")
        continue
    
    text = p.read_text(encoding="utf-8")
    original = text
    
    new_text, fixes = insert_rpc_exception_catch(text)
    
    # Also ensure using Grpc.Core is present
    if "StatusCode.Internal" in new_text and "using Grpc.Core;" not in new_text:
        # Add it
        idx = new_text.find("namespace ")
        if idx > 0:
            new_text = new_text[:idx] + "using Grpc.Core;\n" + new_text[idx:]
    
    if new_text != original and fixes > 0:
        p.write_text(new_text, encoding="utf-8")
        print(f"FIXED {fixes} catch blocks: {rel_path}")
    else:
        # May have been partial fix — check if already partially gated
        has_gate = "catch (RpcException)" in text
        if has_gate:
            print(f"PARTIAL (some methods already gated): {rel_path}")
        else:
            print(f"NEEDS MANUAL REVIEW (no changes applied): {rel_path}")
