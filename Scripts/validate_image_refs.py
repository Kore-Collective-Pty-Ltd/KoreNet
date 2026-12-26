#!/usr/bin/env python3
"""Image-hygiene admission policy (image-hygiene-program Phase 0, action 5).

Fails CI when source files introduce:
  1. Implicit :latest / mutable floating tags (e.g. sql-latest, -latest)
  2. Legacy repository path  korenetsacr.azurecr.io/korenet/api
  3. Contradictory tag+digest pairs (tag containing @sha256 AND a separate digest field,
     or an image string carrying both a tag and a digest that disagree in intent)
  4. Bare Docker-Hub-misdirected KoreNet image refs (korenet/* without registry)

Scopes: yaml/yml/json/sh/ps1/py under charts/, Infrastructure/, _manifests/,
deploy/, config/, k8s/, and repo-root deployment artifacts. Historical
docs/, Receipts/, deliverables/, evidence and inventory files are records
and are excluded.

Exit 0 = clean, 1 = violations (printed).
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INCLUDE_EXT = ('.yaml', '.yml', '.json', '.sh', '.ps1', '.py')
INCLUDE_DIRS = ('charts/', 'infrastructure/', '_manifests/', 'deploy/',
                'config/', 'k8s/', 'estate/', 'scripts/', 'tools/')
INCLUDE_ROOT_FILES = ('api_deployment.yaml', 'values.yaml', 'minimal-values.yaml',
                      'super-minimal-treasury.yaml', 'treasury-direct-deployment.yaml',
                      'koredoctor-direct.yaml', 'korenet-api-deployment-fixed.yaml',
                      'korenet-api-secure-deployment.yaml')
EXCLUDE = re.compile(
    r'(docs/|deliverables/|receipts/|evidence|compliance_|inventory|aks_images|'
    r'audit|m01-evidence|node_modules/|\.git/|omegafinal-library/)', re.I)

LEGACY_REPO = re.compile(r'korenetsacr\.azurecr\.io/korenet/api(?=[:\'"@ ])')
# image-field context: "image:", "imageName":, image =, docker build -t, imagePull
IMAGE_FIELD = re.compile(r'(?:^|[\s"\'])image(?:Name|Ref|URI)?["\']?\s*[:=]|docker\s+build\s+-t|image\s*:', re.I)
FLOATING_TAG = re.compile(r'[\w./-]+:(?:latest|[\w.-]*-latest)\b', re.I)
# bare korenet/api:<tag> only in an image-reference context (not service name:port keys)
BARE_KORENET = re.compile(r'(?<![\w/.-])korenet/(?:api|korenet-api):[\w][\w.-]*')
CONTRADICT_TAG = re.compile(r'tag:\s*["\']?[\w.-]+@sha256:[0-9a-f]{64}')
ALLOW_MUTABLE = re.compile(r'image-hygiene:\s*allow-mutable')


def iter_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        rel_dir = os.path.relpath(dirpath, ROOT).replace('\\', '/') + '/'
        if EXCLUDE.search(rel_dir):
            dirnames[:] = []
            continue
        for fn in filenames:
            if not fn.lower().endswith(INCLUDE_EXT):
                continue
            rel = (rel_dir + fn).lstrip('./')
            in_scope = any(rel.startswith(d) for d in INCLUDE_DIRS) or \
                rel.lower() in INCLUDE_ROOT_FILES
            if in_scope and not EXCLUDE.search(rel):
                yield rel


def check():
    violations = []
    for rel in iter_files():
        path = os.path.join(ROOT, rel)
        try:
            text = open(path, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        in_image_ctx = False
        for i, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith('#') or 'description' in stripped[:20].lower() \
                    or stripped.startswith('"notes"') or stripped.startswith('//'):
                continue
            image_ctx = bool(IMAGE_FIELD.search(line)) and 'vmImage' not in line
            if LEGACY_REPO.search(line):
                violations.append(f'{rel}:{i}: legacy repo korenet/api')
            if image_ctx and FLOATING_TAG.search(line) and not ALLOW_MUTABLE.search(line):
                violations.append(f'{rel}:{i}: mutable/floating tag')
            if image_ctx and BARE_KORENET.search(line):
                violations.append(f'{rel}:{i}: bare registry-less korenet/api ref')
            if CONTRADICT_TAG.search(line):
                violations.append(f'{rel}:{i}: tag field embeds a digest (tag@sha256)')
    return violations


if __name__ == '__main__':
    v = check()
    if v:
        print(f'IMAGE HYGIENE: {len(v)} violation(s)')
        for line in v[:200]:
            print('  ' + line)
        sys.exit(1)
    print('IMAGE HYGIENE: clean')
