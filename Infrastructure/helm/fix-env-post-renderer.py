#!/usr/bin/env python3
"""Helm post-renderer that fixes env var corruption from umbrella chart coalescing.

Helm's values coalescing converts env lists to maps with numeric indices when
umbrella charts have partial subchart overrides. This post-renderer fixes the
rendered output by parsing the corrupted entries back to proper env var format.

Corrupted format:
  - name: "0"
    value: "map[name:ASPNETCORE_ENVIRONMENT value:Production]"

Fixed format:
  - name: ASPNETCORE_ENVIRONMENT
    value: "Production"
"""
import re
import sys


def parse_go_map(s):
    """Parse a Go map string like 'map[name:X value:Y]' into a dict."""
    m = re.match(r'^map\[(.+)\]$', s.strip())
    if not m:
        return None
    inner = m.group(1)
    result = {}
    # Parse key:value pairs - values can contain spaces and nested maps
    # Use a state machine to handle nested map[] brackets
    i = 0
    while i < len(inner):
        # Find key
        colon = inner.find(':', i)
        if colon == -1:
            break
        key = inner[i:colon].strip()
        # Find value - could be a nested map or a simple string
        val_start = colon + 1
        if val_start < len(inner) and inner[val_start:].startswith('map['):
            # Nested map - find matching bracket
            depth = 0
            j = val_start
            while j < len(inner):
                if inner[j] == '[':
                    depth += 1
                elif inner[j] == ']':
                    depth -= 1
                    if depth == 0:
                        result[key] = inner[val_start:j+1]
                        i = j + 2  # skip '] '
                        break
                j += 1
            else:
                result[key] = inner[val_start:]
                break
        else:
            # Simple value - find next key or end
            # Look for ' key:' pattern
            next_key = re.search(r'\s+(\w+):', inner[val_start:])
            if next_key:
                result[key] = inner[val_start:val_start + next_key.start()]
                i = val_start + next_key.start() + 1
            else:
                result[key] = inner[val_start:]
                break
    return result


def fix_env_block(lines):
    """Process lines and fix corrupted env entries."""
    output = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Check for corrupted env entry: - name: "N" or - name: N (where N is a number)
        m = re.match(r'^(\s+)- name: "?(\d+)"?\s*$', line)
        if m and i + 1 < len(lines):
            indent = m.group(1)
            next_line = lines[i + 1]
            # Check if next line has the corrupted value
            vm = re.match(r'^\s+value: "?(map\[.+\])"?\s*$', next_line)
            if vm:
                parsed = parse_go_map(vm.group(1))
                if parsed and 'name' in parsed:
                    env_name = parsed['name']
                    if 'valueFrom' in parsed:
                        # Handle valueFrom (secretKeyRef, configMapKeyRef)
                        vf = parse_go_map(parsed['valueFrom'])
                        if vf:
                            handled = False
                            for ref_type in ('secretKeyRef', 'configMapKeyRef'):
                                if ref_type in vf:
                                    ref_dict = parse_go_map(vf[ref_type])
                                    if ref_dict:
                                        output.append(f"{indent}- name: {env_name}\n")
                                        output.append(f"{indent}  valueFrom:\n")
                                        output.append(f"{indent}    {ref_type}:\n")
                                        for k, v in ref_dict.items():
                                            output.append(f"{indent}      {k}: {v}\n")
                                        handled = True
                                        break
                            if handled:
                                i += 2
                                continue
                        # valueFrom present but could not be parsed — fall through
                        # to emit the original lines unchanged
                    elif 'value' in parsed:
                        env_value = parsed['value']
                        output.append(f"{indent}- name: {env_name}\n")
                        output.append(f'{indent}  value: "{env_value}"\n')
                        i += 2
                        continue
                    # name present but no value/valueFrom handled — fall through
                    # to emit the original lines unchanged
        output.append(line)
        i += 1
    return output


def main():
    lines = sys.stdin.readlines()
    fixed = fix_env_block(lines)
    sys.stdout.writelines(fixed)


if __name__ == '__main__':
    main()
