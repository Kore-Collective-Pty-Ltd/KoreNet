"""Diagnose why services have ready pods but still return 502."""
import subprocess, json

K = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

def run(*args):
    r = subprocess.run([K] + list(args), capture_output=True, text=True)
    return r.stdout.strip()

def diag_service(svc_name, deploy_name):
    print(f"\n{'='*60}")
    print(f"SERVICE: {svc_name}  DEPLOY: {deploy_name}")
    print(f"{'='*60}")

    # Service selector
    selector_raw = run('get', 'svc', svc_name, '-n', 'default', '-o', 'jsonpath={.spec.selector}')
    print(f"SVC selector:    {selector_raw}")

    # Service targetPort
    ports_raw = run('get', 'svc', svc_name, '-n', 'default', '-o', 'jsonpath={.spec.ports}')
    print(f"SVC ports:       {ports_raw}")

    # Endpoints
    ep_raw = run('get', 'endpoints', svc_name, '-n', 'default', '-o', 'json')
    ep = json.loads(ep_raw) if ep_raw else {}
    subsets = ep.get('subsets', [])
    if subsets:
        for s in subsets:
            addrs = [a['ip'] for a in s.get('addresses', [])]
            ports = [p['port'] for p in s.get('ports', [])]
            print(f"EP addresses:    {addrs}")
            print(f"EP ports:        {ports}")
    else:
        not_ready = ep.get('notReadyAddresses', [])
        na = ep.get('notReadyAddresses')
        print(f"EP:              NO READY ENDPOINTS")
        # Check notReady in subsets
        for s in ep.get('subsets', []):
            nr = [a['ip'] for a in s.get('notReadyAddresses', [])]
            if nr:
                print(f"EP notReady:     {nr}")

    # Deployment template labels
    tmpl_labels = run('get', 'deploy', deploy_name, '-n', 'default', '-o', 'jsonpath={.spec.template.metadata.labels}')
    print(f"Deploy labels:   {tmpl_labels}")

    # Deployment selector
    sel_raw = run('get', 'deploy', deploy_name, '-n', 'default', '-o', 'jsonpath={.spec.selector.matchLabels}')
    print(f"Deploy selector: {sel_raw}")

    # Check if pods exist using deploy selector
    sel = json.loads(sel_raw) if sel_raw else {}
    if sel:
        sel_str = ','.join(f'{k}={v}' for k, v in sel.items())
        pods = run('get', 'pods', '-n', 'default', '-l', sel_str, '--no-headers')
        print(f"Pods (by deploy sel): {pods or 'NONE'}")
    
    # Check pod readiness in detail
    pods_json_raw = run('get', 'pods', '-n', 'default', 
                        '-l', ','.join(f'{k}={v}' for k, v in sel.items()) if sel else 'app=NOMATCH',
                        '-o', 'json')
    if pods_json_raw:
        pods_data = json.loads(pods_json_raw)
        for pod in pods_data.get('items', []):
            pod_name = pod['metadata']['name']
            pod_ip = pod.get('status', {}).get('podIP', 'no-ip')
            ready_conditions = [c for c in pod.get('status', {}).get('conditions', []) if c['type'] == 'Ready']
            ready = ready_conditions[0]['status'] if ready_conditions else 'unknown'
            containers_ready = pod.get('status', {}).get('containerStatuses', [])
            cr = containers_ready[0].get('ready', False) if containers_ready else False
            print(f"Pod: {pod_name}  IP: {pod_ip}  Ready: {ready}  ContainerReady: {cr}")


# Sample of failing services
failing_pairs = [
    ('korenet-accounts-orchestrator', 'korenet-accounts-orchestrator'),
    ('korenet-africa-dashboard', 'korenet-africa-dashboard'),
    ('korenet-bonds', 'korenet-bonds'),
    ('korenet', 'korenet'),
    ('koreledger', 'koreledger'),
    ('korenet-korebridge', 'korenet-korebridge'),
    ('korenet-gssc', 'korenet-gssc'),
    ('koreid', 'koreid'),
]

for svc, deploy in failing_pairs:
    diag_service(svc, deploy)

print("\n=DONE=")
