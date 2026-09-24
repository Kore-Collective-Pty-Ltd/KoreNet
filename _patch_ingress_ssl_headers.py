"""
Patch all korenet.cloud ingress YAML files to enforce:
  - nginx.ingress.kubernetes.io/ssl-redirect: "true"
  - nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
  - nginx.ingress.kubernetes.io/configuration-snippet with full HSTS + security headers

Runs 40 files in parallel.
"""

import os
import re
import glob
from concurrent.futures import ThreadPoolExecutor, as_completed

# Security headers to inject via configuration-snippet
SNIPPET_LINES = [
    '  more_set_headers "Strict-Transport-Security: max-age=63072000; includeSubDomains; preload";',
    '  more_set_headers "X-Frame-Options: SAMEORIGIN";',
    '  more_set_headers "X-Content-Type-Options: nosniff";',
    '  more_set_headers "Referrer-Policy: strict-origin-when-cross-origin";',
    '  more_set_headers "X-XSS-Protection: 1; mode=block";',
]


def annotation_indent_str(lines, annotations_line_idx):
    """Return the indentation string used for annotation keys."""
    # Look ahead for first annotation key after 'annotations:'
    for j in range(annotations_line_idx + 1, min(annotations_line_idx + 20, len(lines))):
        l = lines[j]
        if l.strip() and not l.strip().startswith('#'):
            indent = len(l) - len(l.lstrip())
            return ' ' * indent
    # Fallback: use annotations indent + 2
    ann_indent = len(lines[annotations_line_idx]) - len(lines[annotations_line_idx].lstrip())
    return ' ' * (ann_indent + 2)


def patch_content(content, filepath):
    """
    Patch all Ingress annotation blocks in a multi-doc YAML content.
    Returns (new_content, list_of_changes).
    """
    if 'kind: Ingress' not in content:
        return content, []

    lines = content.split('\n')
    result = []
    changes = []

    i = 0
    in_ingress = False
    ingress_k8s_indent = 0  # indent of 'kind: Ingress' line

    in_annotations = False
    annotations_indent = 0   # indent of 'annotations:' line
    annotation_key_indent = 4  # indent of annotation keys
    annotations_start_idx = None  # result index where annotations block started

    # What we've seen in current annotations block
    has_ssl_redirect = False
    has_force_ssl = False
    has_config_snippet = False

    def flush_missing_annotations():
        """Append missing annotations right before current position in result."""
        nonlocal has_force_ssl, has_config_snippet
        pfx = ' ' * annotation_key_indent
        added = []
        if not has_ssl_redirect:
            added.append(f'{pfx}nginx.ingress.kubernetes.io/ssl-redirect: "true"')
        if not has_force_ssl:
            added.append(f'{pfx}nginx.ingress.kubernetes.io/force-ssl-redirect: "true"')
        if not has_config_snippet:
            added.append(f'{pfx}nginx.ingress.kubernetes.io/configuration-snippet: |')
            for sl in SNIPPET_LINES:
                added.append(f'{pfx}{sl}')
        return added

    def reset_ingress_state():
        nonlocal in_ingress, in_annotations, has_ssl_redirect, has_force_ssl
        nonlocal has_config_snippet, annotations_start_idx, in_config_snippet_block
        in_ingress = False
        in_annotations = False
        has_ssl_redirect = False
        has_force_ssl = False
        has_config_snippet = False
        annotations_start_idx = None
        in_config_snippet_block = False

    def reset_annotations_state():
        nonlocal in_annotations, has_ssl_redirect, has_force_ssl
        nonlocal has_config_snippet, annotations_start_idx, in_config_snippet_block
        in_annotations = False
        has_ssl_redirect = False
        has_force_ssl = False
        has_config_snippet = False
        annotations_start_idx = None
        in_config_snippet_block = False

    in_config_snippet_block = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        curr_indent = len(line) - len(line.lstrip()) if stripped else -1

        # ── Document boundary ─────────────────────────────────────────────
        if stripped == '---':
            if in_annotations:
                added = flush_missing_annotations()
                if added:
                    result.extend(added)
                    changes.append(f'  [{os.path.basename(filepath)}] added to annotations before ---')
            reset_ingress_state()
            result.append(line)
            i += 1
            continue

        # ── Detect kind: Ingress ──────────────────────────────────────────
        if re.match(r'^\s*kind:\s*Ingress\s*$', line):
            if in_annotations:
                added = flush_missing_annotations()
                if added:
                    result.extend(added)
                    changes.append(f'  [{os.path.basename(filepath)}] added annotations (new kind hit)')
            reset_ingress_state()
            in_ingress = True
            ingress_k8s_indent = curr_indent
            result.append(line)
            i += 1
            continue

        # ── If not inside an Ingress, pass through ────────────────────────
        if not in_ingress:
            result.append(line)
            i += 1
            continue

        # ── Inside an Ingress resource ────────────────────────────────────

        # Detect leaving the ingress: new top-level resource key at same/lower indent
        if stripped and curr_indent <= ingress_k8s_indent and stripped not in (''):
            if re.match(r'^\s*(apiVersion|kind)\s*:', line) and curr_indent == ingress_k8s_indent:
                if in_annotations:
                    added = flush_missing_annotations()
                    if added:
                        result.extend(added)
                        changes.append(f'  [{os.path.basename(filepath)}] added annotations (resource boundary)')
                reset_ingress_state()
                # Check if the new kind is also Ingress
                if re.match(r'^\s*kind:\s*Ingress\s*$', line):
                    in_ingress = True
                    ingress_k8s_indent = curr_indent
                result.append(line)
                i += 1
                continue

        # ── Detect annotations: block ─────────────────────────────────────
        if re.match(r'^\s*annotations:\s*$', line) and not in_annotations:
            in_annotations = True
            annotations_indent = curr_indent
            annotation_key_indent = annotations_indent + 2
            # Look ahead to find actual key indent (some files use 4 spaces)
            for peek in range(i + 1, min(i + 15, len(lines))):
                pl = lines[peek]
                if pl.strip() and not pl.strip().startswith('#'):
                    pind = len(pl) - len(pl.lstrip())
                    if pind > annotations_indent:
                        annotation_key_indent = pind
                        break
            annotations_start_idx = len(result) + 1
            result.append(line)
            i += 1
            continue

        # ── Inside annotations block ──────────────────────────────────────
        if in_annotations:
            # Leaving annotations: line at same or lower indent as 'annotations:'
            if stripped and curr_indent <= annotations_indent and not in_config_snippet_block:
                # End of annotations block - inject missing entries before this line
                added = flush_missing_annotations()
                if added:
                    result.extend(added)
                    changes.append(f'  [{os.path.basename(filepath)}] +ssl/force-ssl/headers at annotations block end')
                reset_annotations_state()
                result.append(line)
                i += 1
                continue

            # Detect config-snippet (multiline block scalar)
            if re.search(r'nginx\.ingress\.kubernetes\.io/configuration-snippet\s*:', line):
                has_config_snippet = True
                in_config_snippet_block = True
                result.append(line)
                i += 1
                continue

            if in_config_snippet_block:
                # We're inside the block scalar value
                if stripped and curr_indent <= annotation_key_indent:
                    # End of block scalar
                    in_config_snippet_block = False
                    # Now handle this line normally
                    if re.search(r'nginx\.ingress\.kubernetes\.io/ssl-redirect\s*:', line):
                        has_ssl_redirect = True
                    if re.search(r'nginx\.ingress\.kubernetes\.io/force-ssl-redirect\s*:', line):
                        has_force_ssl = True
                    result.append(line)
                    i += 1
                    continue
                else:
                    result.append(line)
                    i += 1
                    continue

            # Normal annotation lines
            if re.search(r'nginx\.ingress\.kubernetes\.io/ssl-redirect\s*:', line):
                has_ssl_redirect = True
                # Ensure value is "true"
                line = re.sub(
                    r'(nginx\.ingress\.kubernetes\.io/ssl-redirect\s*:\s*).*',
                    r'\1"true"',
                    line
                )
            if re.search(r'nginx\.ingress\.kubernetes\.io/force-ssl-redirect\s*:', line):
                has_force_ssl = True
                line = re.sub(
                    r'(nginx\.ingress\.kubernetes\.io/force-ssl-redirect\s*:\s*).*',
                    r'\1"true"',
                    line
                )
            result.append(line)
            i += 1
            continue

        result.append(line)
        i += 1

    # End of file: flush if still in annotations
    if in_annotations:
        added = flush_missing_annotations()
        if added:
            result.extend(added)
            changes.append(f'  [{os.path.basename(filepath)}] added annotations at EOF')

    new_content = '\n'.join(result)
    return new_content, changes


def process_file(filepath):
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            original = f.read()

        new_content, changes = patch_content(original, filepath)

        if new_content != original:
            with open(filepath, 'w', encoding='utf-8', newline='') as f:
                f.write(new_content)
            return filepath, True, changes
        return filepath, False, []
    except Exception as e:
        return filepath, False, [f'ERROR: {e}']


def find_ingress_files(base_dirs):
    files = []
    for d in base_dirs:
        for ext in ('*.yaml', '*.yml'):
            files.extend(glob.glob(os.path.join(d, '**', ext), recursive=True))
    # Deduplicate
    seen = set()
    result = []
    for f in files:
        n = os.path.normpath(f)
        if n not in seen:
            seen.add(n)
            result.append(n)
    return result


EXCLUDED_DIRS = {
    '.git', 'node_modules', 'archive', '__pycache__',
    'ABSA_Treasury_MJ_Laas_100M_20260107_091919',
}
EXCLUDED_FILENAMES = {
    'helm-manifests.yaml', 'all-ingresses.json', 'all-ingresses-fixed.json',
}


def find_all_ingress_files(base):
    """Walk entire workspace, skipping excluded dirs, return files containing 'kind: Ingress'."""
    results = []
    for root, dirs, files in os.walk(base):
        # Prune excluded directories in-place
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for fname in files:
            if fname in EXCLUDED_FILENAMES:
                continue
            if not fname.endswith(('.yaml', '.yml')):
                continue
            fp = os.path.join(root, fname)
            try:
                with open(fp, 'r', encoding='utf-8') as fh:
                    if 'kind: Ingress' in fh.read():
                        results.append(fp)
            except Exception:
                pass
    return results


if __name__ == '__main__':
    base = r'c:\Code\KoreNet\KoreNet'

    ingress_files = find_all_ingress_files(base)
    ingress_files = sorted(set(os.path.normpath(f) for f in ingress_files))

    print(f'Found {len(ingress_files)} files with Ingress resources')
    print('Processing 40 in parallel...\n')

    modified_count = 0
    skipped_count = 0
    error_count = 0

    with ThreadPoolExecutor(max_workers=40) as executor:
        futures = {executor.submit(process_file, fp): fp for fp in ingress_files}
        for future in as_completed(futures):
            fp, changed, changes = future.result()
            rel = os.path.relpath(fp, base)
            if changes and any('ERROR' in c for c in changes):
                print(f'[ERROR] {rel}')
                for c in changes:
                    print(f'  {c}')
                error_count += 1
            elif changed:
                print(f'[PATCHED] {rel}')
                for c in changes:
                    print(c)
                modified_count += 1
            else:
                print(f'[OK]     {rel}')
                skipped_count += 1

    print(f'\n{"="*60}')
    print(f'Patched : {modified_count}')
    print(f'Already OK: {skipped_count}')
    print(f'Errors  : {error_count}')
    print(f'Total   : {len(ingress_files)}')
