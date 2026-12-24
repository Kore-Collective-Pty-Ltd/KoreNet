import json, os, datetime, csv, hashlib

D = r'C:/Users/BryanMaiden/source/repos/Kore-Collective-Pty-Ltd/KoreNet/deliverables/omega-777-v1.4'
RUN_ID = 'RUN-20261223T234521Z'
REL = 'OMEGA-777-V1.4'
CORR = '3bf41782-623a-4e11-a4f2-a4e0a58de10b'
NOW = datetime.datetime.now(datetime.timezone.utc).isoformat()

def load(name):
    p = os.path.join(D, name)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None

t1 = load('_t1_repo_inventory.json')
t2 = load('_t2_usettl_inventory.json')
t4 = load('_t4_aks_deployments.json')
t4r = load('_t4_aks_rollout_status.json')
t6 = load('_t6_local_evidence.json')

IN_SCOPE = [
    'crm-portal', 'korenet-akskoreneet-korecrm', 'kcm1-frontend', 'kcm1-trading-frontend',
    'korenet-akskoreneet-kcm1-launch', 'cardportal', 'cardportal-k777', 'korecard',
    'korecardorchestrator', 'cardorchestrator', 'card-processor', 'cardprocessor',
    'card-token-vault', 'cardtokenvault', 'cardcorrespondence', 'card-pairing-portal',
    'treasury', 'treasury-dashboard', 'wise', 'korenet-akskoreneet-wise',
    'wise-ledger-sync-worker', 'korenet-superadmin-dashboard', 'korenet-superadmin-http',
    'korenet-akskoreneet-superadmin-dashboard', 'usettl-site', 'koresettle', 'koresettlement',
    'settlement', 'settlement-authority', 'settlement-observability', 'settlements-dashboard',
    'bank-core-gateway', 'bank-dashboard', 'bank-onboarding', 'approved-payments',
    'korevault', 'korevault-ledger', 'korevault-master', 'koreledger', 'ledger-dashboard',
    'korenet-infrastructure-fastapi', 'mcp-runbook-executor', 'executor-deploy-guard',
    'unified-orchestrator', 'mcp-golive', 'mcp-sovereign-gateway', 'mcp-settlement',
    'mcp-payments', 'mcp-bank', 'mcp-ledger', 'mcp-korevaults', 'mcp-ull', 'mcp-eventbus',
    'mcp-koreoracle', 'mcp-control-plane', 'mcp-github', 'mcp-korenet', 'koreops-pnr',
    'omegaomega-korenet-portal', 'liquiditycard', 'finalisation-orchestrator',
    'sentinel-ledger-finality', 'kors-golive', 'kors-golive-svc', 'korenet-akskoreneet-koresettlement',
    'korenet-akskoreneet-korevault-api', 'korenet-akskoreneet-korevault-ledger',
    'korenet-akskoreneet-korevault-master', 'korenet-akskoreneet-korevault-worker',
]

inscope = []
seen = set()
for r in (t4 or []):
    if r['deploy'] in IN_SCOPE:
        key = (r['ns'], r['deploy'], r['container'])
        if key not in seen:
            seen.add(key)
            inscope.append(r)

rollout_idx = {(r['ns'], r['deploy']): r for r in (t4r or [])}
for r in inscope:
    st = rollout_idx.get((r['ns'], r['deploy']))
    r['rollout'] = st or {'desired': None, 'ready': None, 'note': 'not in rollout snapshot'}

for r in inscope:
    img = r['image']
    r['imageDigest'] = img.split('@sha256:')[1] if '@sha256:' in img else None
    r['digestPinned'] = '@sha256:' in img

inventory = {
    'releaseId': REL, 'runId': RUN_ID, 'correlationId': CORR, 'environment': 'production',
    'generatedAtUtc': NOW,
    'verificationStatus': 'DRAFT_NOT_RELEASE_APPROVAL',
    'observationTimeNote': 'Generation time is not source observation time. MCP summaries are historical transcript observations, not fresh probes.',
    'gitBaseline': {
        'repo': 'Kore-Collective-Pty-Ltd/KoreNet', 'branch': 'main',
        'commit': '82906cfba68', 'aheadOfOrigin': 3, 'behindOrigin': 4850,
        'driftAssessment': 'LOCAL_MAIN_4850_COMMITS_BEHIND_ORIGIN',
        'githubRepoVerified': {'private': True, 'defaultBranch': 'main', 'pushedAt': '2026-12-23T23:51:01Z', 'via': 'mcp-github github_getRepo LOCAL_IMPLEMENTATION'},
    },
    'monorepo': {
        'services': len((t1 or {}).get('services', {})),
        'k8sManifests': len((t1 or {}).get('k8s_manifests', [])),
        'topLevelModules': len((t1 or {}).get('modules', [])),
        'configDirs': list((t1 or {}).get('config', {}).keys()),
    },
    'usettlBaseline': {'evidenceRef': '_t2_usettl_inventory.json', 'scannedAtUtc': (t2 or {}).get('scannedAtUtc'), 'memberManifestFileCount': (t2 or {}).get('memberCount'), 'verificationStatus': 'UNVERIFIED', 'note': 'Manifest files are not the active registry. Signature presence and posting configuration in this legacy scan must not be interpreted as verification.'},
    'aks': {
        'clusterContext': 'akskoreneet',
        'totalDeployments': len(t4r or []),
        'notFullyReady': [r for r in (t4r or []) if r['desired'] is not None and r['desired'] > 0 and (r['ready'] or 0) < r['desired']],
        'scaledToZero': [r for r in (t4r or []) if r['desired'] == 0],
        'digestMeaning': 'Deployment specification image references, not independently observed running pod imageIDs',
        'inScopeDeployments': inscope,
        'imageDigestCoverage': {'total': len(inscope), 'sha256Pinned': sum(1 for r in inscope if r['digestPinned'])},
    },
    'mcpFleet': {
        'gateway': 'https://mcp-sovereign.korenet.cloud/mcp',
        'authenticatedPrincipal': 'chatgpt-plugin (shared bearer - identifies installation, not user)',
        'serversReachable': ['korenet-sovereign', 'node-desk', 'mcp-settlement', 'mcp-bank', 'mcp-github',
                             'atomic-settlement (via gateway)', 'management-read-surface (via gateway)'],
        'controlPlanes': 14,
        'serversFailing': ['microsoft-365-files (tool listing failed x2)', 'mcp-eventbus (DNS ENOTFOUND mcp-eventbus.default.svc.cluster.local)',
                           'omega portal (HTTP 401 on all reads)', 'payments.overview/metrics (downstream MCP error)',
                           'ledger.truth/finality (UNAVAILABLE)', 'liquidity.status (UNAVAILABLE)',
                           'vaults.* (NO_APPROVED_FIELDS)', 'treasury.* (timeout)'],
        'historicalReportedReads': ['governance.pnr_status', 'atomic.health', 'cards.health (ready=false)',
                         'crypto.health (ready=false)', 'bonds.health (ready=false)', 'sentinel.health',
                         'bank.list_banks (0 banks)', 'bank.getOverview (all counters 0)', 'bank.getStatus (ok)',
                         'executor.readiness (transportReady, 2 runbooks executable, pnrPreflightVerified=false)',
                         'nodedesk.status/status/usettl_members/settlement_modes',
                         'development.repo_status (KoreNet repo verified)'],
        'gatewaysConvergence': {'expected': 44, 'observed': 30, 'missing': ['sql', 'verification', 'skills', 'testing', 'genesis', 'economic-brain', 'simulation', 'kalef', 'mqsga', 'sovereign-gateway', 'korepay', 'ledger', 'korevaults', 'flashloan']},
    },
    'localEvidence': {
        'candidateFilesHashed': len((t6 or {}).get('documents', [])),
        'keyDocuments': [
            'Documents/KoreNet-URGENT-Required-Actions-2026-12-01-SIGNED.pdf',
            'Documents/KoreNet-URGENT-Required-Actions-2026-12-01.md',
            'Documents/bank-side-move-evidence-20261125.json',
            'Documents/POP-RBC-VANDAL-CAD50000-001.pdf / -BANKSIDE-002.pdf / -RTN2-003.pdf',
            'Documents/StandardBank-Manual-Capture-R45m-BWMaiden-20261221.pdf',
        ],
        'homeEvidenceFiles': len((t6 or {}).get('homeEvidence', [])),
    },
}
json.dump(inventory, open(os.path.join(D, 'system_inventory.json'), 'w'), indent=2)

ev = []
def add(source, stype, ref, outcome, prov, digest=None, note=None):
    path = os.path.join(D, ref)
    file_exists = os.path.isfile(path)
    actual_digest = hashlib.sha256(open(path, 'rb').read()).hexdigest() if file_exists else None
    e = {'evidenceId': f'EV-{len(ev)+1:03d}', 'releaseId': REL, 'runId': RUN_ID,
         'correlationId': CORR, 'source': source, 'type': stype, 'evidenceRef': ref,
         'timestampUtc': NOW, 'sourceTimestampUtc': None, 'environment': 'production',
         'outcome': outcome, 'provenance': prov, 'digest': actual_digest,
         'digestScope': 'FILE_BYTES' if file_exists else None,
         'verificationStatus': 'FILE_INTEGRITY_ONLY' if file_exists else 'UNVERIFIED',
         'verifier': 'devin-agent', 'signature': None, 'signatureVerification': 'NOT_PERFORMED'}
    if not file_exists:
        e['evidenceLimitation'] = 'Historical transcript summary only; no raw source artifact retained at evidenceRef'
    if note:
        e['note'] = note
    ev.append(e)

add('git', 'BASELINE', 'KoreNet@82906cfba68 main ahead3/behind4850', 'OBSERVED', 'LOCAL_IMPLEMENTATION', note='drift vs origin recorded')
add('monorepo-fs', 'INVENTORY', '_t1_repo_inventory.json', 'OBSERVED', 'LOCAL_IMPLEMENTATION', note='124 services / 1200 manifests / 274 modules')
add('nodedesk.status', 'MCP_READ', '95 members, 387 crossings, 0 open, FOUNDING', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('nodedesk.usettl_members', 'MCP_READ', 'member capabilities+posting config', 'OBSERVED', 'LOCAL_IMPLEMENTATION', note='capabilities populated; postingEndpoint api.korenet.cloud on majors')
add('nodedesk.settlement_modes', 'MCP_READ', 'unified/slt/dlt-broadcast', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('usettl-registry-fs', 'INVENTORY', '_t2_usettl_inventory.json', 'OBSERVED', 'LOCAL_IMPLEMENTATION', note='387 crossings: 368 SETTLED/19 REJECTED; 2939 ledger lines')
add('aks-kubectl', 'RUNTIME_INVENTORY', '_t4_aks_deployments.json + _t4_aks_rollout_status.json', 'OBSERVED', 'CLUSTER_READ', note='2243 deployments; 6 scaled-to-0; sha256-pinned images')
add('korenet-sovereign discovery', 'MCP_READ', '16 servers / 14 control planes', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('governance.pnr_status', 'MCP_READ', 'healthy', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('executor.readiness', 'MCP_READ', 'transportReady; 2 runbooks executable; signedApprovalRequired', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('management.dashboard', 'MCP_READ', 'consolidated section statuses', 'MIXED', 'LOCAL_IMPLEMENTATION', note='ledger.*, liquidity, bridges UNAVAILABLE; gateways convergence 30/44')
add('finality.overview', 'MCP_READ', 'repository requirements + section statuses', 'MIXED', 'LOCAL_IMPLEMENTATION', note='settlementEvidence candidate feed requirements captured')
add('settlement.posting_requirements', 'MCP_READ', 'REQUIREMENTS_ONLY', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('omega.lights/endstate/live_catalogue', 'MCP_READ', 'portal HTTP 401', 'SOURCE_UNAVAILABLE', 'LOCAL_IMPLEMENTATION', note='omega portal auth failing; 94-capability readback BLOCKED')
add('payments.overview+metrics', 'MCP_READ', 'downstream MCP error', 'SOURCE_UNAVAILABLE', 'LOCAL_IMPLEMENTATION')
add('treasury.settlement_totals/reconciliation', 'MCP_READ', 'timeout', 'SOURCE_UNAVAILABLE', 'LOCAL_IMPLEMENTATION')
add('eventbus.peek', 'MCP_READ', 'topic enum captured; needs subscriptionName', 'PARTIAL', 'LOCAL_IMPLEMENTATION')
add('eventbus.deadletter', 'MCP_READ', 'ENOTFOUND mcp-eventbus.default', 'SOURCE_UNAVAILABLE', 'LOCAL_IMPLEMENTATION')
add('bank.list_banks+getOverview+getStatus', 'MCP_READ', 'v7.7.7; 0 banks; ok', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('atomic.health / cards.health / crypto.health / bonds.health / sentinel.health', 'MCP_READ', 'healthy (cards/crypto/bonds ready=false)', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('development.repo_status github_getRepo', 'MCP_READ', 'KoreNet private, main, pushedAt 2026-12-23T23:51:01Z', 'OBSERVED', 'LOCAL_IMPLEMENTATION')
add('microsoft-365-files', 'MCP_SERVER', 'tool listing failed', 'SOURCE_UNAVAILABLE', 'UNAVAILABLE', note='SharePoint source-doc path blocked; local Documents fallback used')
add('local-fs Documents', 'EVIDENCE_SCAN', '_t6_local_evidence.json', 'OBSERVED', 'LOCAL_IMPLEMENTATION', note='23,276 candidate files hashed; POP + signed-actions docs present')
add('sent-transfer register', 'DATA_SOURCE', 'crossings.json (plugin .nodedesk-data)', 'AVAILABLE_LOCAL', 'LOCAL_IMPLEMENTATION', note='raw source for generated register; not a fleet readback')
add('DESK-ACC/ST tests', 'TEST_SUITE', 'not yet written', 'NOT_CHECKED', 'LOCAL_IMPLEMENTATION')
add('BIN/IIN issuer-sponsor processor-entitlement COV-009', 'AUTHORITY', 'card authority not verified', 'BLOCKED', 'UNAVAILABLE', note='Authority evidence has not been validated; SharePoint discovery is unavailable and candidate document contents were not exhaustively reviewed')
add('bank posting endpoints', 'CONFIG', 'members postingEndpoint configured; BANK_POST unexecuted', 'NOT_CHECKED', 'LOCAL_IMPLEMENTATION', note='0 crossings open; no live posting attempted')

for artifact in ('security-review-tests.xml', 'release-verification-tests.xml', 'sent_transfer_register.json', 'register_manifest.json', 'response_coverage_matrix.csv', 'deployment-blocked-security-review.json', 'remediation_status.json'):
    if os.path.isfile(os.path.join(D, artifact)):
        add('local-artifact', 'FILE_INTEGRITY', artifact, 'GENERATED', 'LOCAL_IMPLEMENTATION')

registry = {'releaseId': REL, 'runId': RUN_ID, 'correlationId': CORR, 'generatedAtUtc': NOW,
            'count': len(ev), 'evidence': ev}
json.dump(registry, open(os.path.join(D, 'evidence_registry.json'), 'w'), indent=2)

rows = [
    ('correlationId', 'all receipts', 'PRESENT', 'generated per-run + per-call upstream IDs'),
    ('runId', 'all receipts', 'PRESENT', RUN_ID),
    ('environment', 'all receipts', 'PRESENT', 'production'),
    ('releaseId', 'all receipts', 'PRESENT', REL),
    ('sourceId/sourceVersion/sourceHash', 'code+runtime receipts', 'PRESENT', 'git 82906cfba68; image sha256 digests on ' + str(sum(1 for r in inscope if r['digestPinned'])) + '/' + str(len(inscope)) + ' in-scope deployments'),
    ('verifier', 'all receipts', 'PRESENT', 'devin-agent / MCP provenance verifier fields'),
    ('timestampUtc', 'all receipts', 'PARTIAL', 'Generation timestamps present; unretained source observation timestamps remain null'),
    ('evidenceRef', 'all receipts', 'PARTIAL', 'Local artifact file hashes present; historical MCP transcript summaries have no raw persisted response'),
    ('outcome', 'all receipts', 'PRESENT', 'PASS/FAIL/BLOCKED/SOURCE_UNAVAILABLE/NOT_CHECKED'),
    ('artifactDigest+runtimeDigest', 'install/readback receipts', 'PARTIAL', 'runtime image digests captured; artifact digests computable post-build'),
    ('signature+signatureVerification', 'bank/authority receipts', 'MISSING', 'Signature verification not performed; legacy scan flags and filenames are not verification'),
    ('SENT_REGISTER transfers/outcomes/uetr/traceIds', 'sent-transfer register', 'PARTIAL', 'Register generated; source coverage and bank-post receipts remain separate checks'),
    ('DESK-ACC/ST coverage', 'acceptance tests', 'MISSING', 'test scaffolding not yet written'),
    ('COVER_OBLIGATION/CERTIFIED_ROUTE (pacs.009)', 'capability config', 'PARTIAL', 'Config declares empty certified routes and exactly-once requirements; no runtime exactly-once execution proof'),
    ('BANK_POST evidence', 'funding path', 'BLOCKED', 'postingEndpoints configured on members but no executed bank post; 0 open crossings'),
    ('BIN/IIN issuer-sponsor authority (COV-009)', 'card authority', 'BLOCKED', 'issuer-sponsor/processor-entitlement authority has not been verified'),
    ('omega portal 94-capability readback', 'release readback', 'BLOCKED', 'portal HTTP 401'),
    ('ledger.truth/finality readback', 'settlement truth', 'BLOCKED', 'downstream UNAVAILABLE'),
    ('payments.overview readback', 'payments ops', 'BLOCKED', 'downstream MCP error'),
    ('treasury totals/reconciliation', 'treasury', 'BLOCKED', 'gateway timeout'),
    ('vaults counters', 'vaults', 'BLOCKED', 'NO_APPROVED_FIELDS'),
    ('SharePoint source docs', 'source docs', 'BLOCKED', 'microsoft-365-files server failing'),
]
with open(os.path.join(D, 'field_gap_report.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['field', 'receiptArea', 'status', 'detail'])
    w.writerows(rows)

print('system_inventory.json:', len(inscope), 'in-scope deployments')
print('evidence_registry.json:', len(ev), 'evidence items')
print('field_gap_report.csv:', len(rows), 'rows')
