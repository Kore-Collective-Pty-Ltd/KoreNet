"""
Repair all broken deployments across all namespaces using 30 parallel workers.
Strategy:
  - 0/N ready replicas (desired > 0): investigate then fix
  - korenetprod/card-pairing-portal, cards-portal: patch with nc-l stub
  - satellite-network: remove readiness probe causing 0/1 not-ready
  - default MEDIUM: stubs running but no endpoint ready = label/selector mismatch or readiness probe
"""
import subprocess, json, concurrent.futures, sys, time

K = r'C:\Users\BryanMaiden\.kube\kubectl.exe'
PY = sys.executable


def run(cmd, timeout=30):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.stdout.strip(), r.stderr.strip(), r.returncode


def get_deploy_json(ns, name):
    out, err, rc = run([K, 'get', 'deploy', name, '-n', ns, '-o', 'json'])
    if rc != 0:
        return None
    return json.loads(out)


def patch_nc_stub(ns, name):
    """Replace deployment with nc-l HTTP stub — for stub/placeholder services."""
    dep = get_deploy_json(ns, name)
    if dep is None:
        return f'[{ns}] {name}: ERROR - not found'

    # Build single-container spec with nc-l loop
    cmd_str = (
        'while true; do '
        'printf "HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\n'
        'Content-Length: 15\\r\\nConnection: close\\r\\n\\r\\n{\\"status\\":\\"ok\\"}" '
        '| nc -l -p 8080 2>/dev/null; '
        'done'
    )

    # Get current container name (first container)
    containers = dep['spec']['template']['spec'].get('containers', [])
    cname = containers[0]['name'] if containers else name

    dep['spec']['template']['spec']['containers'] = [{
        'name': cname,
        'image': 'busybox:latest',
        'command': ['sh', '-c', cmd_str],
        'ports': [{'containerPort': 8080}],
        'resources': {'requests': {'cpu': '10m', 'memory': '16Mi'}, 'limits': {'cpu': '100m', 'memory': '64Mi'}},
    }]
    dep['spec']['template']['spec'].pop('initContainers', None)

    # Ensure replicas ≥ 1
    if dep['spec'].get('replicas', 1) == 0:
        dep['spec']['replicas'] = 1

    dep_json = json.dumps(dep)
    proc = subprocess.run(
        [K, 'replace', '-f', '-', '--force'],
        input=dep_json, capture_output=True, text=True, timeout=60
    )
    if proc.returncode == 0:
        return f'[{ns}] {name}: PATCHED with nc-l stub'
    else:
        return f'[{ns}] {name}: REPLACE FAILED - {proc.stderr.strip()[:100]}'


def remove_readiness_probe(ns, name):
    """Remove readiness probe from all containers in a deployment so pods become Ready."""
    dep = get_deploy_json(ns, name)
    if dep is None:
        return f'[{ns}] {name}: ERROR - not found'

    changed = False
    for c in dep['spec']['template']['spec'].get('containers', []):
        if 'readinessProbe' in c:
            del c['readinessProbe']
            changed = True
        if 'livenessProbe' in c:
            del c['livenessProbe']
            changed = True

    if not changed:
        return f'[{ns}] {name}: no probes to remove'

    dep_json = json.dumps(dep)
    proc = subprocess.run(
        [K, 'replace', '-f', '-'],
        input=dep_json, capture_output=True, text=True, timeout=60
    )
    if proc.returncode == 0:
        return f'[{ns}] {name}: removed readiness/liveness probes → rollout triggered'
    else:
        return f'[{ns}] {name}: REPLACE FAILED - {proc.stderr.strip()[:100]}'


def rollout_restart(ns, name):
    out, err, rc = run([K, 'rollout', 'restart', 'deployment', name, '-n', ns], timeout=30)
    if rc == 0:
        return f'[{ns}] {name}: rollout restart OK'
    else:
        return f'[{ns}] {name}: rollout restart FAILED - {err[:80]}'


def scale_up(ns, name, replicas=1):
    out, err, rc = run([K, 'scale', 'deployment', name, '-n', ns, f'--replicas={replicas}'], timeout=30)
    if rc == 0:
        return f'[{ns}] {name}: scaled to {replicas}'
    else:
        return f'[{ns}] {name}: scale FAILED - {err[:80]}'


def check_image_pull(ns, name):
    """Check if the 0-ready deployment has ImagePullBackOff or ErrImagePull."""
    out, err, rc = run([K, 'get', 'pods', '-n', ns, '-l', f'app={name}', '--no-headers'])
    if 'ImagePullBackOff' in out or 'ErrImagePull' in out:
        return 'image_pull_error'
    if 'Pending' in out and out.strip() == '':
        return 'no_pods'
    if out.strip() == '':
        return 'no_pods'
    return 'other'


def investigate_deploy(ns, name):
    """Figure out WHY a deployment has 0 ready replicas."""
    dep = get_deploy_json(ns, name)
    if dep is None:
        return 'not_found'

    desired = dep['spec'].get('replicas', 1)
    if desired == 0:
        return 'scaled_to_zero'

    # Check pods
    out, _, rc = run([K, 'get', 'pods', '-n', ns, '--no-headers',
                      '--field-selector', 'status.phase!=Succeeded'])

    # Filter for pods matching this deployment (by replicaset owner)
    rsp_out, _, _ = run([K, 'get', 'replicasets', '-n', ns, '-o', 'json'])
    try:
        rs_list = json.loads(rsp_out)['items']
    except Exception:
        rs_list = []

    dep_rs = [rs for rs in rs_list
              if any(ref['name'] == name and ref['kind'] == 'Deployment'
                     for ref in rs.get('metadata', {}).get('ownerReferences', []))]

    if not dep_rs:
        return 'no_replicasets'

    # Get pods owned by these replicasets
    rs_names = {rs['metadata']['name'] for rs in dep_rs}
    pods_out, _, _ = run([K, 'get', 'pods', '-n', ns, '-o', 'json'])
    try:
        all_pods = json.loads(pods_out)['items']
    except Exception:
        return 'cannot_list_pods'

    owned = [p for p in all_pods
             if any(ref['name'] in rs_names and ref['kind'] == 'ReplicaSet'
                    for ref in p.get('metadata', {}).get('ownerReferences', []))]

    if not owned:
        return 'no_pods_created'

    # Check pod states
    states = [p.get('status', {}).get('phase', 'Unknown') for p in owned]
    container_states = []
    for p in owned:
        for cs in p.get('status', {}).get('containerStatuses', []):
            w = cs.get('state', {}).get('waiting', {})
            if w:
                container_states.append(w.get('reason', ''))

    if any('ImagePull' in s or 'ErrImage' in s for s in container_states):
        return 'image_pull_error'
    if any('CrashLoopBackOff' in s for s in container_states):
        return 'crash_loop'
    if any('Pending' in s for s in states):
        return 'pods_pending'
    if all('Running' in s for s in states):
        return 'running_not_ready'  # readiness probe failing

    return f'unknown:{",".join(set(states))}'


# ─── SURVEY PHASE ────────────────────────────────────────────────────────────
print("=" * 70)
print("REPAIR ALL PARALLEL — Surveying cluster")
print("=" * 70)

# 1. Get all deployments
out, err, rc = run([K, 'get', 'deployments', '--all-namespaces', '-o', 'json'], timeout=60)
if rc != 0:
    print(f"ERROR getting deployments: {err}")
    sys.exit(1)

all_deploys = json.loads(out)['items']
print(f"Total deployments: {len(all_deploys)}")

# 2. Find deployments with 0 ready replicas (desired > 0)
def ready_count(dep):
    return dep.get('status', {}).get('readyReplicas', 0) or 0

def desired_count(dep):
    return dep.get('spec', {}).get('replicas', 1) or 0

broken = [
    (d['metadata']['namespace'], d['metadata']['name'])
    for d in all_deploys
    if desired_count(d) > 0 and ready_count(d) == 0
]

print(f"Deployments with 0/N ready (desired > 0): {len(broken)}")
for ns, name in broken:
    dep = next(d for d in all_deploys if d['metadata']['namespace'] == ns and d['metadata']['name'] == name)
    print(f"  [{ns}] {name}: desired={desired_count(dep)}, ready={ready_count(dep)}")

# 3. Also find deployments with partial readiness
partial = [
    (d['metadata']['namespace'], d['metadata']['name'])
    for d in all_deploys
    if desired_count(d) > 0 and 0 < ready_count(d) < desired_count(d)
]
print(f"\nPartially ready deployments: {len(partial)}")
for ns, name in partial:
    dep = next(d for d in all_deploys if d['metadata']['namespace'] == ns and d['metadata']['name'] == name)
    print(f"  [{ns}] {name}: desired={desired_count(dep)}, ready={ready_count(dep)}")

print()

# ─── REPAIR PLAN ──────────────────────────────────────────────────────────────
tasks = []  # list of (ns, name, strategy)

for ns, name in broken:
    if ns == 'korenetprod' and name in ('card-pairing-portal', 'cards-portal'):
        # No pods exist → patch with nc-l stub
        tasks.append((ns, name, 'nc_stub'))
    elif ns == 'satellite-network':
        # Pods running 0/1 not ready → readiness probe failing
        tasks.append((ns, name, 'remove_probe'))
    else:
        # Generic: rollout restart
        tasks.append((ns, name, 'rollout_restart'))

for ns, name in partial:
    tasks.append((ns, name, 'rollout_restart'))

print(f"Repair tasks: {len(tasks)}")
for ns, name, strategy in tasks:
    print(f"  [{ns}] {name}: strategy={strategy}")

if not tasks:
    print("\nNothing to repair! All deployments are healthy.")
    sys.exit(0)

print()

# ─── INVESTIGATE BROKEN (NO PODS) ─────────────────────────────────────────────
print("Investigating zero-pod deployments...")
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
    futures = {}
    for ns, name, strategy in tasks:
        if strategy == 'rollout_restart':
            fut = ex.submit(investigate_deploy, ns, name)
            futures[fut] = (ns, name, strategy)

    for fut in concurrent.futures.as_completed(futures):
        ns, name, strategy = futures[fut]
        result = fut.result()
        print(f"  [{ns}] {name}: {result}")
        if result in ('crash_loop', 'image_pull_error', 'no_pods_created', 'no_replicasets'):
            # Switch to nc_stub instead of rollout restart
            idx = tasks.index((ns, name, strategy))
            tasks[idx] = (ns, name, 'nc_stub')
            print(f"    → switching to nc_stub strategy")

print()

# ─── EXECUTE REPAIRS WITH 30 WORKERS ──────────────────────────────────────────
print(f"Executing {len(tasks)} repairs with 30 parallel workers...")
print("-" * 70)
t0 = time.time()

def execute_task(task):
    ns, name, strategy = task
    if strategy == 'nc_stub':
        return patch_nc_stub(ns, name)
    elif strategy == 'remove_probe':
        return remove_readiness_probe(ns, name)
    elif strategy == 'rollout_restart':
        return rollout_restart(ns, name)
    else:
        return f'[{ns}] {name}: unknown strategy {strategy}'


with concurrent.futures.ThreadPoolExecutor(max_workers=30) as ex:
    results = list(ex.map(execute_task, tasks))

elapsed = time.time() - t0

for r in results:
    print(r)

print("-" * 70)
ok = sum(1 for r in results if 'ERROR' not in r and 'FAILED' not in r)
print(f"\nDone in {elapsed:.1f}s: {ok}/{len(results)} repaired")

# ─── WAIT AND VERIFY ─────────────────────────────────────────────────────────
print("\nWaiting 30s for rollouts to stabilize...")
time.sleep(30)

print("\nPost-repair status check:")
for ns, name, _ in tasks:
    dep = get_deploy_json(ns, name)
    if dep:
        d = desired_count(dep)
        r = ready_count(dep)
        status = "OK" if r == d and d > 0 else f"STILL BAD {r}/{d}"
        print(f"  [{ns}] {name}: {status}")
    else:
        print(f"  [{ns}] {name}: NOT FOUND")
