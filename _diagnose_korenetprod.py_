"""Diagnose and fix korenetprod card-pairing-portal and cards-portal."""
import subprocess, json, sys

K = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return r.stdout.strip(), r.stderr.strip(), r.returncode

for name in ['card-pairing-portal', 'cards-portal']:
    ns = 'korenetprod'
    print(f"\n{'='*60}")
    print(f"[{ns}] {name}")
    out, err, rc = run([K, 'get', 'deploy', name, '-n', ns, '-o', 'json'])
    if rc != 0:
        print(f"  ERROR: {err}")
        continue
    dep = json.loads(out)
    spec = dep['spec']
    status = dep['status']
    print(f"  replicas: {spec.get('replicas')}")
    print(f"  readyReplicas: {status.get('readyReplicas', 0)}")
    print(f"  selector: {spec.get('selector', {}).get('matchLabels', {})}")
    print(f"  pod template labels: {spec['template']['metadata'].get('labels', {})}")
    print(f"  containers: {[c['name'] + ':' + c['image'] for c in spec['template']['spec'].get('containers', [])]}")

    # Check replicasets
    rs_out, _, _ = run([K, 'get', 'replicasets', '-n', ns, '-o', 'json'])
    rs_list = json.loads(rs_out)['items']
    owned_rs = [rs for rs in rs_list
                if any(ref['name'] == name and ref['kind'] == 'Deployment'
                       for ref in rs.get('metadata', {}).get('ownerReferences', []))]
    print(f"  replicasets owned: {[rs['metadata']['name'] + ' desired=' + str(rs['spec'].get('replicas',0)) for rs in owned_rs]}")

    # Check pods
    pods_out, _, _ = run([K, 'get', 'pods', '-n', ns, '-o', 'json'])
    pods = json.loads(pods_out)['items']
    rs_names = {rs['metadata']['name'] for rs in owned_rs}
    owned_pods = [p for p in pods
                  if any(ref['name'] in rs_names and ref['kind'] == 'ReplicaSet'
                         for ref in p.get('metadata', {}).get('ownerReferences', []))]
    print(f"  pods owned: {len(owned_pods)}")
    for p in owned_pods[:3]:
        phase = p.get('status', {}).get('phase', 'Unknown')
        cstates = [cs.get('state', {}) for cs in p.get('status', {}).get('containerStatuses', [])]
        print(f"    {p['metadata']['name']}: phase={phase} states={cstates}")

    # Check events
    ev_out, _, _ = run([K, 'get', 'events', '-n', ns, '--field-selector',
                        f'involvedObject.name={name}', '--sort-by=.lastTimestamp'])
    if ev_out:
        print(f"  events:\n    " + ev_out.replace('\n', '\n    '))
