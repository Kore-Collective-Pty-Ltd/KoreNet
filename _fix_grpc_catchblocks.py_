#!/usr/bin/env python3
"""
Fix gRPC files that have catch (Exception ex) { throw; } but are missing
catch (RpcException) { throw; } before them.
This ensures all gRPC errors are properly wrapped as RpcExceptions.
Also fixes plain 'throw;' in generic catch to throw proper RpcException.
"""
import re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")

TARGET_FILES = [
    r"LICK.Module\Services\LICKGrpcService.cs",
    r"Sentinel.ForceClear\Application\Services\SentinelGrpcService.cs",
    r"Sentinel.Module\Grpc\SentinelGrpcService.cs",
    r"SmartContracts.Module\Services\SmartContractsGrpcService.cs",
    r"ULL.Module\Services\ULLGrpcService.cs",
    r"KoreVaultDAO.Module\Services\AssetTokenizationService.cs",
]

def fix_exception_catches(path: Path) -> int:
    """
    Transforms:
        catch (Exception ex)
        {
            _logger.LogError(...);
            throw;
        }
    Into:
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(...);
            throw new RpcException(new Status(StatusCode.Internal, $"Method failed: {ex.Message}"));
        }
    """
    text = path.read_text(encoding="utf-8")
    original = text
    
    # Pattern: catch (Exception ex) { ... throw; } (where the throw; is a bare rethrow)
    # We need to:
    # 1. Insert "catch (RpcException) { throw; }" BEFORE the existing catch
    # 2. Replace "throw;" with "throw new RpcException(new Status(StatusCode.Internal, ex.Message));"
    
    count = 0
    
    # Find all "catch (Exception" patterns preceded by a closing brace (end of try block)
    # Pattern: look for catch blocks that have bare throw;
    
    # Strategy: find each `catch (Exception` that doesn't have a preceding `catch (RpcException)`
    i = 0
    result_parts = []
    last_pos = 0
    
    while True:
        # Find next catch (Exception
        m = re.search(r'(\s+)catch\s*\(Exception\s+\w+\)', text[i:])
        if not m:
            break
        
        abs_pos = i + m.start()
        indent = m.group(1).replace('\n', '')  # just the indentation on that line
        
        # Check if there's already a catch (RpcException) just before this
        preceding = text[max(0, abs_pos-200):abs_pos]
        if 'catch (RpcException)' in preceding or 'catch(RpcException)' in preceding:
            i = i + m.end()
            continue
        
        # Find the catch block body
        catch_header_end = i + m.end()
        # Find opening brace
        brace_pos = text.find('{', catch_header_end)
        if brace_pos == -1:
            i = catch_header_end
            continue
        
        # Find matching closing brace
        depth = 1
        j = brace_pos + 1
        while j < len(text) and depth > 0:
            if text[j] == '{':
                depth += 1
            elif text[j] == '}':
                depth -= 1
            j += 1
        catch_end = j  # position after closing }
        
        catch_block = text[brace_pos:catch_end]
        
        # Check if block contains bare "throw;"
        if not re.search(r'\bthrow\s*;', catch_block):
            # Already has throw new ... or no throw
            i = catch_header_end
            continue
        
        # Fix: replace bare "throw;" with RpcException throw
        fixed_catch_block = re.sub(
            r'(\s+)throw\s*;',
            r'\1throw new RpcException(new Status(StatusCode.Internal, ex.Message));',
            catch_block
        )
        
        # Build the replacement: insert catch (RpcException) before, then fix the catch block
        newline_indent = "\n" + indent
        rpc_catch = f"{newline_indent}catch (RpcException) {{ throw; }}"
        
        # Reconstruct: everything before abs_pos + rpc_catch + the catch (Exception ...) + fixed body
        result_parts.append(text[last_pos:abs_pos])
        result_parts.append(rpc_catch)
        result_parts.append(text[abs_pos:brace_pos])
        result_parts.append(fixed_catch_block)
        last_pos = catch_end
        count += 1
        
        i = catch_end
    
    result_parts.append(text[last_pos:])
    
    if count == 0:
        return 0
    
    new_text = "".join(result_parts)
    
    # Ensure StatusCode is available
    if "StatusCode.Internal" in new_text and "using Grpc.Core;" not in new_text:
        last_using = new_text.rfind("using ")
        if last_using != -1:
            eol = new_text.find("\n", last_using) + 1
            new_text = new_text[:eol] + "using Grpc.Core;\n" + new_text[eol:]
    
    if new_text != original:
        path.write_text(new_text, encoding="utf-8")
    return count


print("=== Fixing bare-rethrow catch blocks in gRPC services ===")
print()

total = 0
for rel_path in TARGET_FILES:
    p = ROOT / rel_path
    if not p.exists():
        print(f"  MISSING: {rel_path}")
        continue
    n = fix_exception_catches(p)
    if n > 0:
        print(f"  FIXED {n} catch block(s): {rel_path}")
        total += n
    else:
        # Check if it still needs work
        text = p.read_text(encoding="utf-8")
        if "catch (RpcException)" not in text and "catch(RpcException)" not in text:
            print(f"  NEEDS MANUAL REVIEW: {rel_path}")
        else:
            print(f"  ALREADY OK: {rel_path}")

print()
print(f"=== Complete: {total} catch blocks fixed ===")
