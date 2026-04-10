#!/usr/bin/env python3
import subprocess, sys

# Simplified autonomous controller loop

def run(cmd):
    print('+', cmd)
    return subprocess.call(cmd, shell=True)

print('=== AUTONOMOUS MODE START ===')

# 1. ingest
run('python3 scripts/live_ingestion_azure.py')

# 2. hydrate + preflight
run('python3 scripts/bob_the_builder_orchestrator.py --dry-run')
rc = run('python3 deploy/korenet-prod/policy/preflight/strict_validation.py')
if rc != 0:
    print('Policy failed, aborting')
    sys.exit(1)

# 3. canary wave
print('Running canary wave...')
rc = run('bash scripts/deploy-prod.sh --dry-run')
if rc != 0:
    print('Canary failed, stopping')
    sys.exit(1)

# 4. full rollout
print('Promoting rollout...')
rc = run('bash scripts/deploy-prod.sh')
if rc != 0:
    print('Rollout failed, rollback recommended')
    sys.exit(1)

print('=== AUTONOMOUS MODE COMPLETE ===')
