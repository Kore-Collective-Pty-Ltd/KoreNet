#Requires -Version 7.0
<#
.SYNOPSIS
    Assess and remediate ingress configuration + backend readiness across AKS.
.DESCRIPTION
    1. Remove stale duplicate ingresses in non-default namespaces
    2. Fix wildcard mTLS annotation (same-namespace secret)
    3. Fix known ingress port mismatches
    4. Scale deployments backing ingresses with zero endpoints to 1 replica
    5. Probe all default-namespace hosts and write report
#>
param(
    [string]$IngressIp = "172.191.98.135",
    [switch]$SkipProbe,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ReportDir = Join-Path $Root 'artifacts/ingress_remediation'
New-Item -ItemType Directory -Force -Path $ReportDir | Out-Null
$Stamp = Get-Date -Format 'yyyyMMddHHmmss'
$ReportJson = Join-Path $ReportDir "ingress-report-$Stamp.json"

Write-Host "=== Ingress remediation ($Stamp) ===" -ForegroundColor Cyan

# --- 1. Wildcard mTLS same-namespace ---
$mtlsPatch = Join-Path $Root '_cluster_patches/wildcard-mtls-same-namespace.json'
if (Test-Path $mtlsPatch) {
    Write-Host "Patching korenet-cloud-wildcard mTLS secret reference..."
    if (-not $DryRun) {
        kubectl patch ingress korenet-cloud-wildcard -n korenet --type=json --patch-file $mtlsPatch 2>$null
    }
}

# --- 2. Stale duplicate ingresses ---
Write-Host "Removing stale non-default ingress duplicates..."
if (-not $DryRun) {
    & (Join-Path $PSScriptRoot 'Remove-StaleNonDefaultIngresses.ps1')
}

# --- 3. Port mismatch fixes ---
$portPatches = @(
    @{ Ing = 'atomicswap'; Ns = 'default'; Patch = '[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/port/number","value":8080}]' },
    @{ Ing = 'cardcorrespondence'; Ns = 'default'; Patch = '[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/port/number","value":80}]' },
    @{ Ing = 'sentinel-web-legacy-alias'; Ns = 'default'; Patch = '[{"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/port/number","value":8080}]' }
)
foreach ($p in $portPatches) {
    if (kubectl get ingress $p.Ing -n $p.Ns --no-headers 2>$null) {
        Write-Host "Patching port: $($p.Ns)/$($p.Ing)"
        if (-not $DryRun) {
            kubectl patch ingress $p.Ing -n $p.Ns --type=json -p $p.Patch 2>$null
        }
    }
}

# --- 4. Scale zero-endpoint backends (default namespace) ---
Write-Host "Scaling deployments with ingress but zero endpoints..."
$ingJson = kubectl get ingress -n default -o json | ConvertFrom-Json
$epJson = kubectl get endpoints -n default -o json | ConvertFrom-Json
$deployJson = kubectl get deploy -n default -o json | ConvertFrom-Json

$epReady = @{}
foreach ($ep in $epJson.items) {
    $ready = 0
    foreach ($sub in ($ep.subsets | Where-Object { $_ })) {
        $ready += @($sub.addresses).Count
    }
    $epReady[$ep.metadata.name] = $ready
}

$svcNeeded = [System.Collections.Generic.HashSet[string]]::new()
foreach ($ing in $ingJson.items) {
    foreach ($rule in ($ing.spec.rules | Where-Object { $_ })) {
        foreach ($path in ($rule.http.paths | Where-Object { $_ })) {
            $sname = $path.backend.service.name
            if ($sname) { $svcNeeded.Add($sname) }
        }
    }
}

$scaled = @()
foreach ($svcName in $svcNeeded) {
    $ready = $epReady[$svcName]
    if ($null -eq $ready) { continue }
    if ($ready -gt 0) { continue }
    $dep = $deployJson.items | Where-Object { $_.metadata.name -eq $svcName } | Select-Object -First 1
    if (-not $dep) {
        $dep = $deployJson.items | Where-Object {
            $_.spec.selector.matchLabels.app -eq $svcName -or
            $_.metadata.name -like "*$svcName*"
        } | Select-Object -First 1
    }
    if (-not $dep) { continue }
    $replicas = $dep.spec.replicas
    if ($replicas -eq 0) {
        Write-Host "  scale $($dep.metadata.name) 0 -> 1"
        if (-not $DryRun) {
            kubectl scale deployment $dep.metadata.name -n default --replicas=1
        }
        $scaled += $dep.metadata.name
    }
}

# --- 5. KoreSafe wrong image ---
Write-Host "Rolling koresafe if deployment exists..."
if (kubectl get deploy koresafe -n default --no-headers 2>$null) {
    $tag = 'fix-20260608'
    $img = "korenetsacr.azurecr.io/koresafe:$tag"
    if (-not $DryRun) {
        kubectl set image deployment/koresafe koresafe=$img -n default 2>$null
        kubectl rollout status deployment/koresafe -n default --timeout=300s 2>$null
    }
}

# --- 6. Assess ---
$assessScript = Join-Path $Root '.tmp/assess_ingresses.py'
@'
import json, subprocess, concurrent.futures, collections
from datetime import datetime, timezone

IP = subprocess.check_output(['powershell','-NoProfile','-Command',
    '(kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath="{.status.loadBalancer.ingress[0].ip}")'],
    text=True).strip() or "172.191.98.135"

ing = json.loads(subprocess.check_output(['kubectl','get','ingress','-A','-o','json'], text=True))
svc = {(i['metadata']['namespace'], i['metadata']['name']): i
       for i in json.loads(subprocess.check_output(['kubectl','get','svc','-A','-o','json'], text=True))['items']}
ep = {(i['metadata']['namespace'], i['metadata']['name']): sum(len(s.get('addresses',[])) for s in i.get('subsets',[]) or [])
      for i in json.loads(subprocess.check_output(['kubectl','get','endpoints','-A','-o','json'], text=True))['items']}

struct_issues = []
hosts = {}
for item in ing['items']:
    ns, name = item['metadata']['namespace'], item['metadata']['name']
    for rule in item.get('spec',{}).get('rules',[]) or []:
        host = rule.get('host')
        if not host: continue
        for path in (rule.get('http',{}) or {}).get('paths',[]) or []:
            sref = path.get('backend',{}).get('service',{})
            sname = sref.get('name')
            pnum = sref.get('port',{}).get('number')
            if not sname:
                struct_issues.append({'type':'no_backend','ingress':f'{ns}/{name}','host':host})
                continue
            rns = ns if (ns,sname) in svc else 'default' if ('default',sname) in svc else None
            if not rns:
                struct_issues.append({'type':'missing_svc','ingress':f'{ns}/{name}','host':host,'svc':sname})
                continue
            ports = [p.get('port') for p in svc[(rns,sname)]['spec'].get('ports',[])]
            if pnum and pnum not in ports:
                struct_issues.append({'type':'bad_port','ingress':f'{ns}/{name}','host':host,'svc':sname,'want':pnum,'have':ports})
            ready = ep.get((rns,sname), 0)
            hosts.setdefault(host, {'ingress':f'{ns}/{name}','svc':f'{rns}/{sname}','endpoints':ready})

def probe(host):
    for path in ('/health','/ready','/'):
        try:
            r = subprocess.run(['curl','-sk','--max-time','8','--resolve',f'{host}:443:{IP}',
                '-o','NUL','-w','%{http_code}',f'https://{host}{path}'], capture_output=True, text=True, timeout=12)
            code = (r.stdout or '').strip() or '000'
            if code: return host, path, code
        except Exception:
            return host, path, 'ERR'
    return host, '/health', '000'

probe_results = []
if hosts:
    with concurrent.futures.ThreadPoolExecutor(max_workers=32) as ex:
        for res in ex.map(probe, sorted(hosts.keys())):
            probe_results.append(res)

codes = collections.Counter(c for _,_,c in probe_results)
ok_codes = {'200','204','301','302','307','308','401'}
hard = [(h,p,c) for h,p,c in probe_results if c not in ok_codes and c not in ('404','403')]

report = {
    'timestamp': datetime.now(timezone.utc).isoformat(),
    'ingress_ip': IP,
    'ingress_count': len(ing['items']),
    'unique_hosts': len(hosts),
    'structural_issues': struct_issues,
    'http_codes': dict(codes),
    'reachable_ok': sum(1 for _,_,c in probe_results if c in ok_codes),
    'hard_errors': len(hard),
    'scaled_deployments': [],
}
print(json.dumps(report, indent=2))
'@ | Set-Content -Path $assessScript -Encoding utf8

if (-not $SkipProbe) {
    $assessOut = python $assessScript
    $assessOut | Set-Content -Path $ReportJson -Encoding utf8
    Write-Host $assessOut
    Write-Host "Report: $ReportJson" -ForegroundColor Green
}

Write-Host "Remediation pass complete." -ForegroundColor Green
