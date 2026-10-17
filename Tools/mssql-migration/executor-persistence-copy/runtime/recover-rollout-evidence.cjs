const { createHash } = require('node:crypto');
const { writeFile } = require('node:fs/promises');
const path = require('node:path');
const RUNBOOK = 'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03';
const TENANT = 'c44685be-fd01-4433-a3b6-c46d3e11b82c';
const CLUSTER = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourcegroups/korenetprod/providers/microsoft.containerservice/managedclusters/akskoreneet';
const WORKSPACE = '6a1f4113-41c9-4893-a0fa-82f0becb4cca';
const sha256 = value => createHash('sha256').update(value).digest('hex');
const digest = /^[a-f0-9]{64}$/;
const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
const image = /^korenetsacr\.azurecr\.io\/(?:mcp\/runbook-executor|mcp-runbook-executor)@sha256:[a-f0-9]{64}$/;

function originalScope(row) {
  if (row.tenant_id?.toLowerCase() !== TENANT || row.runbook_id !== RUNBOOK || row.phase !== 'ACCEPTED'
    || !uuid.test(row.correlation_id) || !digest.test(row.parameters_sha256) || !digest.test(row.result_sha256)
    || typeof row.result !== 'string' || sha256(row.result) !== row.result_sha256)
    throw new Error('ORIGINAL_ROLLOUT_SCOPE_OR_INTEGRITY_INVALID');
  const stored = JSON.parse(row.result);
  const text = stored.result?.script?.stdoutTail;
  if (typeof text !== 'string') throw new Error('ORIGINAL_HANDOFF_SHAPE_UNKNOWN');
  const field = name => new RegExp(`(?:^|\\n)${name}=([^\\r\\n]+)`).exec(text)?.[1];
  const jobName = field('job'), targetImage = field('targetImage');
  const correlationId = row.correlation_id.toLowerCase();
  if (jobName !== `executor-rollout-${correlationId.slice(0, 12)}` || !image.test(targetImage))
    throw new Error('ORIGINAL_HANDOFF_BINDING_INVALID');
  return { tenantId: TENANT, runbookId: RUNBOOK, correlationId, jobName, targetImage,
    parametersSha256: row.parameters_sha256, resultSha256: row.result_sha256 };
}

function assessArchivedRollout(row, logs, pods) {
  const scope = originalScope(row);
  const report = { ...scope, status: 'UNRESOLVED_ARCHIVE_EVIDENCE', historicalPhase: 'ACCEPTED',
    phaseChanged: false, executionReplayed: false, signed: false, requiresOperatorReview: true,
    evidence: [], limitations: ['Archive observations do not authorize a history update or prove source/target writer freeze.'] };
  const matches = value => value.resourceId?.toLowerCase() === CLUSTER
    && value.namespace === 'korenet-copilot' && value.controllerName === scope.jobName;
  const podRows = pods.filter(matches);
  const failed = podRows.some(pod => pod.podStatus === 'Failed');
  const succeeded = podRows.filter(pod => pod.podStatus === 'Succeeded' && pod.containerStatus === 'terminated'
    && pod.containerStatusReason === 'Completed' && uuid.test(pod.podUid));
  const successLogs = logs.filter(log => matches(log) && log.containerName === 'rollout'
    && log.verifiedImage === scope.targetImage && digest.test(log.rawLineSha256));
  const contrary = logs.some(log => matches(log) && log.verifiedImage && log.verifiedImage !== scope.targetImage);
  if (contrary || (failed && (succeeded.length || successLogs.length))) {
    report.status = 'CONFLICTING_ARCHIVE_EVIDENCE'; return report;
  }
  if (failed) {
    const createdAt = Date.parse(row.created_at_utc), acceptedAt = Date.parse(row.accepted_at_utc);
    report.evidence = podRows.filter(pod => pod.podStatus === 'Failed' && pod.containerStatus === 'terminated'
      && uuid.test(pod.podUid) && typeof pod.podName === 'string' && pod.podName.startsWith(`${scope.jobName}-`)
      && Number.isFinite(Date.parse(pod.observedAtUtc)) && acceptedAt >= createdAt
      && Date.parse(pod.observedAtUtc) >= acceptedAt && Date.parse(pod.observedAtUtc) - acceptedAt <= 7200000)
      .map(pod => ({ workspaceId: WORKSPACE, clusterResourceId: pod.resourceId, namespace: pod.namespace,
        podName: pod.podName, podUid: pod.podUid, terminalObservedAtUtc: pod.observedAtUtc,
        observedPodStatus: pod.podStatus, observedContainerStatus: pod.containerStatus,
        observedContainerReason: pod.containerStatusReason }));
    if (report.evidence.length) report.status = 'REVIEWABLE_POD_FAILURE_EVIDENCE_NOT_APPLIED';
    report.limitations.push('A failed pod does not independently prove Job finality, rollback success or the deployed image.');
    return report;
  }
  const terminalUids = new Set(succeeded.map(pod => pod.podUid.toLowerCase()));
  if (terminalUids.size !== 1) return report;
  for (const log of successLogs) {
    const pod = succeeded.find(value => value.podName === log.podName);
    if (!pod) continue;
    const verifiedAt = Date.parse(log.observedAtUtc), terminalAt = Date.parse(pod.observedAtUtc);
    const acceptedAt = Date.parse(row.accepted_at_utc), createdAt = Date.parse(row.created_at_utc);
    if (![verifiedAt, terminalAt, acceptedAt, createdAt].every(Number.isFinite)
      || acceptedAt < createdAt || verifiedAt < acceptedAt || terminalAt < verifiedAt || verifiedAt - acceptedAt > 7200000
      || terminalAt - acceptedAt > 7200000) continue;
    report.evidence.push({ workspaceId: WORKSPACE, clusterResourceId: log.resourceId, namespace: log.namespace,
      podName: pod.podName, podUid: pod.podUid, verifiedImage: log.verifiedImage,
      verifiedAtUtc: log.observedAtUtc, terminalObservedAtUtc: pod.observedAtUtc,
      rawLineSha256: log.rawLineSha256 });
  }
  if (report.evidence.length) report.status = 'REVIEWABLE_COMPLETION_EVIDENCE_NOT_APPLIED';
  return report;
}

module.exports = { originalScope, assessArchivedRollout, RUNBOOK, TENANT, CLUSTER, WORKSPACE };

function archiveScope(rows) {
  const names = new Set();
  const items = rows.map(row => {
    const scope = originalScope(row);
    if (names.has(scope.jobName)) throw new Error('AMBIGUOUS_JOB_PREFIX');
    names.add(scope.jobName);
    for (const time of [row.search_start_utc, row.search_end_utc])
      if (typeof time !== 'string' || !/^\d{4}-\d{2}-\d{2}T[0-9:.]+Z$/.test(time) || !Number.isFinite(Date.parse(time)))
        throw new Error('ARCHIVE_WINDOW_INVALID');
    return `${JSON.stringify(scope.jobName)},datetime(${row.search_start_utc}),datetime(${row.search_end_utc})`;
  });
  return `let scopes=datatable(jobName:string,searchStart:datetime,searchEnd:datetime)[${items.join(',')}];`;
}

async function collectArchive(output) {
  const sql = require('mssql');
  const { AzureCliCredential } = require('@azure/identity');
  const credential = new AzureCliCredential({ tenantId: TENANT });
  const token = await credential.getToken('https://database.windows.net/.default');
  const pool = new sql.ConnectionPool({ server: 'korenet-sql-san-prod.database.windows.net', database: 'KoreNetProd',
    authentication: { type: 'azure-active-directory-access-token', options: { token: token.token } },
    options: { encrypt: true, trustServerCertificate: false }, connectionTimeout: 10000, requestTimeout: 15000 });
  let rows;
  try {
    await pool.connect();
    const identity = (await pool.request().query("SELECT DB_NAME() AS database_name, CONVERT(nvarchar(256),SERVERPROPERTY('ServerName')) AS server_name")).recordset;
    if (identity.length !== 1 || identity[0].database_name !== 'KoreNetProd' || identity[0].server_name !== 'korenet-sql-san-prod')
      throw new Error('DATABASE_IDENTITY_MISMATCH');
    rows = (await pool.request().input('tenantId', sql.UniqueIdentifier, TENANT)
      .input('runbookId', sql.NVarChar(200), RUNBOOK).query(`SELECT TOP (101)
        CONVERT(varchar(36),tenant_id) AS tenant_id, CONVERT(varchar(36),correlation_id) AS correlation_id,
        runbook_id,phase,parameters_sha256,result,result_sha256,
        CONVERT(varchar(33),created_at,126)+'Z' AS created_at_utc,
        CONVERT(varchar(33),recorded_at,126)+'Z' AS accepted_at_utc,
        CONVERT(varchar(33),DATEADD(minute,-1,created_at),126)+'Z' AS search_start_utc,
        CONVERT(varchar(33),DATEADD(hour,2,created_at),126)+'Z' AS search_end_utc
        FROM executor_persistence.runs WHERE tenant_id=@tenantId AND runbook_id=@runbookId AND phase='ACCEPTED'
        ORDER BY created_at,correlation_id`)).recordset;
  } finally { await pool.close(); }
  if (!rows.length || rows.length > 100) throw new Error('ACCEPTED_SEARCH_SCOPE_EMPTY_OR_TOO_LARGE');
  const scope = archiveScope(rows);
  const archiveToken = await credential.getToken('https://api.loganalytics.io/.default');
  async function query(text) {
    const response = await fetch(`https://api.loganalytics.azure.com/v1/workspaces/${WORKSPACE}/query`, {
      method: 'POST', signal: AbortSignal.timeout(120000), headers: {
        Authorization: `Bearer ${archiveToken.token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: text, timespan: 'P35D' }),
    });
    if (!response.ok) throw new Error(`ARCHIVE_QUERY_HTTP_${response.status}`);
    const body = await response.json();
    if (body.error || !Array.isArray(body.tables) || body.tables.length !== 1) throw new Error('ARCHIVE_RESPONSE_PARTIAL_OR_INVALID');
    const table = body.tables[0];
    if (!Array.isArray(table.columns) || !Array.isArray(table.rows) || table.rows.length > 10000)
      throw new Error('ARCHIVE_RESULT_LIMIT_OR_SHAPE');
    return { querySha256: sha256(text), rows: table.rows.map(values => Object.fromEntries(table.columns.map((column, index) => [column.name, values[index]]))) };
  }
  const logs = await query(`${scope} ContainerLogV2
    | where _ResourceId =~ '${CLUSTER}' and PodNamespace == 'korenet-copilot' and ContainerName == 'rollout'
    | extend controllerName=extract('^(executor-rollout-[a-f0-9-]{12})-',1,PodName), message=tostring(LogMessage)
    | where message startswith 'rollout verified: '
    | join kind=inner scopes on $left.controllerName == $right.jobName
    | where TimeGenerated between (searchStart .. searchEnd)
    | project observedAtUtc=tostring(TimeGenerated),resourceId=tostring(_ResourceId),namespace=PodNamespace,
      controllerName,podName=PodName,containerName=ContainerName,
      verifiedImage=extract('rollout verified: (korenetsacr[.]azurecr[.]io/[^ ]+@sha256:[a-f0-9]{64})',1,message),
      rawLineSha256=hash_sha256(message)`);
  const pods = await query(`${scope} KubePodInventory
    | where _ResourceId =~ '${CLUSTER}' and Namespace == 'korenet-copilot' and ControllerKind == 'Job'
    | join kind=inner scopes on $left.ControllerName == $right.jobName
    | where TimeGenerated between (searchStart .. searchEnd)
    | project observedAtUtc=tostring(TimeGenerated),resourceId=tostring(_ResourceId),namespace=Namespace,
      controllerName=ControllerName,podName=Name,podUid=tostring(PodUid),podStatus=PodStatus,
      containerStatus=ContainerStatus,containerStatusReason=ContainerStatusReason`);
  const report = { schema: 'korenet.executor-archive-evidence-review/v1', observedAtUtc: new Date().toISOString(),
    database: 'KoreNetProd', tenantId: TENANT, workspaceId: WORKSPACE, clusterResourceId: CLUSTER,
    queryHashes: { ContainerLogV2: logs.querySha256, KubePodInventory: pods.querySha256 },
    originalSqlScope: rows.map(row => ({ ...originalScope(row), createdAtUtc: row.created_at_utc,
      acceptedAtUtc: row.accepted_at_utc, searchStartUtc: row.search_start_utc, searchEndUtc: row.search_end_utc })),
    archiveRows: { logs: logs.rows, pods: pods.rows },
    assessments: rows.map(row => assessArchivedRollout(row, logs.rows, pods.rows)),
    phaseChanged: false, executionReplayed: false, signed: false, writerFreezeProven: false,
    limitations: ['Workspace retention is 30 days as independently observed; absent older rows do not prove failure.',
      'Evidence supports operator review only; historical state has not been changed.'] };
  await writeFile(output, `${JSON.stringify(report, null, 2)}\n`, { flag: 'wx', mode: 0o600 });
  process.stdout.write(`${JSON.stringify({ status: 'ARCHIVE_REVIEW_PACKET_CREATED', output, writesToDatabase: false,
    assessments: report.assessments.map(item => ({ correlationId: item.correlationId, status: item.status })) })}\n`);
}

if (require.main === module) void (async () => {
  const [flag, output] = process.argv.slice(2);
  if (flag !== '--output' || !output || !path.isAbsolute(output)) throw new Error('ABSOLUTE_REVIEW_OUTPUT_REQUIRED');
  await collectArchive(output);
})().catch(error => {
  process.stderr.write(`${JSON.stringify({ status: 'ARCHIVE_REVIEW_NOT_COMPLETED',
    code: /^ARCHIVE_|^ORIGINAL_|^DATABASE_|^ACCEPTED_|^AMBIGUOUS_/.test(error.message) ? error.message : 'AUTHENTICATION_OR_RUNTIME_UNAVAILABLE',
    phaseChanged: false, executionReplayed: false })}\n`);
  process.exitCode = 1;
});