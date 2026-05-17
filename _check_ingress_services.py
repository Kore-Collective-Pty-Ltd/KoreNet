import subprocess, json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

result = subprocess.run([KUBECTL, 'get', 'ingress', '-n', 'default', '-o', 'json'], capture_output=True, text=True)
data = json.loads(result.stdout)

for ing in data['items']:
    for rule in ing.get('spec', {}).get('rules', []):
        host = rule.get('host', '')
        if 'accounts' in host or True:  # check all hosts
            paths = rule.get('http', {}).get('paths', [])
            for p in paths:
                svc = p['backend'].get('service', {})
                svc_name = svc.get('name', '?')
                svc_port = svc.get('port', {}).get('number', '?')
                print(f"{host} -> {svc_name}:{svc_port}")
