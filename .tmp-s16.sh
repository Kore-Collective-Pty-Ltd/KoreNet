set -euo pipefail
python3 - <<'PY'
import json, os, datetime, glob
# Recompute decision from published verification evidence only - no assumed state.
verdict = 'HOLD'
basis = 'no runtime verification evidence evaluated'
evidence = []
staging = os.environ.get('BUILD_ARTIFACTSTAGINGDIRECTORY', '.')
for p in glob.glob(os.path.join(staging, 'verification', '**', 'runtime-verification.json'), recursive=True) + \
         glob.glob(os.path.join(os.environ.get('SYSTEM_DEFAULTWORKINGDIRECTORY', '.'), '**', 'runtime-verification.json'), recursive=True) + \
         glob.glob('runtime-verification.json'):
    try:
        d = json.load(open(p)); evidence.append(d)
        blocking = d.get('supplementalBlocking') or []
        if d.get('allHealthReady') and d.get('runtimeIntegrityPass') and                               not blocking and d.get('decisionInput') == 'GO':
            verdict = 'GO'
            basis = ('all evidence classes verified: health/readiness, zero drift, '
                     'authenticated production readback, cross-system sync, '
                     'rollback verification, build/commit/deploy-time provenance')
        elif d.get('allHealthReady') and d.get('runtimeIntegrityPass'):
            if verdict != 'GO':
                verdict = 'CONDITIONAL_GO'
            basis = ('runtime health and integrity verified; supplemental evidence '
                     'incomplete: ' + '; '.join(blocking[:8] or ['producer output missing']))
        elif d.get('allHealthReady'):
            if verdict != 'GO':
                verdict = 'CONDITIONAL_GO'
            basis = 'health ready; runtime integrity or supplemental evidence incomplete'
    except Exception:
        pass
receipt = {
  'correlationId': '$(CORRELATION_ID)',
  'causationId': '$(CAUSATION_ID)',
  'generatedAtUtc': datetime.datetime.utcnow().isoformat()+'Z',
  'directive': 'GO LIVE',
  'decision': verdict,
  'decisionBasis': basis,
  'trafficEnableClaimed': verdict == 'GO',
  'productionVerified': verdict == 'GO',
  'evidence': evidence,
}
os.makedirs('golive', exist_ok=True)
open('golive/unified-go-live-receipt.json','w').write(json.dumps(receipt, indent=2))
print(json.dumps(receipt, indent=2))
PY
