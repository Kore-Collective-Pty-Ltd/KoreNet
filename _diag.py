import subprocess, json

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, shell=True)
    return r.stdout.strip()

# Get RS for the 3 problem deployments
print("=== ReplicaSets ===")
rs_out = run("kubectl get rs -n default --no-headers")
for line in rs_out.splitlines():
    if any(x in line for x in ['alie', 'azureaifoundry', 'african-ai-engine']):
        print(line)

print("\n=== Pods (filtered) ===")
pod_out = run("kubectl get pod -n default --no-headers")
for line in pod_out.splitlines():
    if any(x in line for x in ['alie', 'azureaifoundry', 'african-ai-engine']):
        print(line)

# Get the new RS pod logs for alie
print("\n=== alie new RS pod logs (tail 20) ===")
# Find new RS pod for alie (NOT 5ff77bdc4c)
alie_pods = [l for l in pod_out.splitlines() if 'alie-' in l and '5ff77bdc4c' not in l]
if alie_pods:
    pod_name = alie_pods[0].split()[0]
    print("Pod:", pod_name)
    log = run(f"kubectl logs {pod_name} -n default --all-containers --tail=20 2>&1")
    print(log)
else:
    print("No new RS alie pod found")

# Get alie deployment container specs to see if command override is there
print("\n=== alie deployment containers (command/image) ===")
deploy_out = run("kubectl get deployment alie -n default -o json")
try:
    d = json.loads(deploy_out)
    for c in d['spec']['template']['spec']['containers']:
        print("Container:", c['name'])
        print("  image:", c.get('image','?'))
        print("  command:", c.get('command','(not set)'))
        lp = c.get('livenessProbe',{}).get('httpGet',{})
        print("  liveness port:", lp.get('port','?'))
except Exception as e:
    print("parse err:", e)
    print(deploy_out[:300])

# Get african-ai-engine deployment - check command and probe
print("\n=== african-ai-engine deployment containers ===")
deploy_out2 = run("kubectl get deployment african-ai-engine -n default -o json")
try:
    d2 = json.loads(deploy_out2)
    for c in d2['spec']['template']['spec']['containers']:
        print("Container:", c['name'])
        print("  image:", c.get('image','?'))
        print("  command:", c.get('command','(not set)'))
        lp = c.get('livenessProbe',{}).get('httpGet',{})
        print("  liveness port:", lp.get('port','?'))
except Exception as e:
    print("parse err:", e)
