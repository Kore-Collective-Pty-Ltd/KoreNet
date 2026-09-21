#requires -Version 7
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$context = 'akskoreneet'
$executorNamespace = 'korenet-copilot'
$pnrNamespace = 'korenet'

function Get-KubernetesJson {
    param([string[]] $Arguments)
    $output = & kubectl --context $context @Arguments -o json
    if ($LASTEXITCODE -ne 0) { throw 'Kubernetes inventory read failed.' }
    return ($output | ConvertFrom-Json -AsHashtable)
}

$pods = Get-KubernetesJson -Arguments @(
    'get', 'pods', '-n', $executorNamespace, '-l', 'app=mcp-runbook-executor'
)
$service = Get-KubernetesJson -Arguments @('get', 'service', 'koreops-pnr', '-n', $pnrNamespace)
$endpoints = Get-KubernetesJson -Arguments @('get', 'endpoints', 'koreops-pnr', '-n', $pnrNamespace)
$targets = @('koreops-pnr.korenet.svc.cluster.local', 'koreops-pnr.korenet.svc.cluster.local.', $service.spec.clusterIP)
foreach ($subset in $endpoints.subsets) {
    foreach ($address in $subset.addresses) { $targets += $address.ip }
}
$targets = @($targets | Sort-Object -Unique)
if (-not $pods.items.Count) { throw 'No executor pods found.' }
if (-not ($service.spec.ports | Where-Object { $_.port -eq 8080 })) {
    throw 'PNR service no longer exposes port 8080.'
}
$targetsJson = ConvertTo-Json -InputObject $targets -Compress
$probe = @'
const http = require('node:http');
const dns = require('node:dns').promises;
const fs = require('node:fs');
const { performance } = require('node:perf_hooks');
async function probe(host) {
  const started = performance.now();
  await new Promise(resolve => {
    const request = http.get({host, port: 8080,
      path: '/api/v1/pnr/go-live/status', agent: false}, response => {
      console.log(JSON.stringify({host, status: response.statusCode,
        elapsedMs: Math.round(performance.now() - started)}));
      response.resume();
      clearTimeout(deadline);
      resolve();
    });
    const deadline = setTimeout(() => request.destroy(new Error('probe_timeout')), 10000);
    request.on('error', error => {
      clearTimeout(deadline);
      console.log(JSON.stringify({host, error: error.code || error.message,
        elapsedMs: Math.round(performance.now() - started)}));
      resolve();
    });
  });
}
async function probeFetch(host) {
  const started = performance.now();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 3000);
  try {
    const response = await fetch(`http://${host}:8080/api/v1/pnr/go-live/status`, {
      method: 'GET', redirect: 'error', signal: controller.signal
    });
    console.log(JSON.stringify({client: 'fetch', host, status: response.status,
      elapsedMs: Math.round(performance.now() - started)}));
    if (response.body) await response.body.cancel();
  } catch (error) {
    console.log(JSON.stringify({client: 'fetch', host,
      error: controller.signal.aborted ? 'probe_timeout' : error.name,
      causeCode: error.cause?.code,
      elapsedMs: Math.round(performance.now() - started)}));
  } finally {
    clearTimeout(timer);
  }
}
async function main(targets) {
  const resolverOptions = fs.readFileSync('/etc/resolv.conf', 'utf8')
    .split('\n').filter(line => /^(options|search|nameserver)\s/.test(line));
  console.log(JSON.stringify({nodeVersion: process.version, resolverOptions}));
  try {
    const result = await Promise.race([
      dns.lookup('koreops-pnr.korenet.svc.cluster.local', {all: true}),
      new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error('dns_timeout')), 10000);
        timer.unref();
      })
    ]);
    console.log(JSON.stringify({dns: result}));
  } catch (error) {
    console.log(JSON.stringify({dnsError: error.code || error.message}));
  }
  for (const host of targets) {
    await probe(host);
    await probeFetch(host);
  }
}
'@
$probe += "`nmain($targetsJson).catch(error => { console.error(error.message); process.exitCode = 1; });"

foreach ($pod in $pods.items) {
    if ($pod.status.phase -ne 'Running') { throw "Executor pod is not Running: $($pod.metadata.name)" }
    Write-Output "Executor: $($pod.metadata.name); node: $($pod.spec.nodeName)"
    $probe | & kubectl --context $context -n $executorNamespace exec -i $pod.metadata.name `
        -c mcp-runbook-executor -- node
    if ($LASTEXITCODE -ne 0) { throw "Probe could not run in $($pod.metadata.name)." }
}