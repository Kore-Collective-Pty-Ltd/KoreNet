import json
import subprocess

def get_rs(name):
    out = subprocess.run(['kubectl','get','rs',name,'-n','default','-o','json'],
                         capture_output=True, text=True)
    return json.loads(out.stdout)

healthy = get_rs('cryptohost-cryptohost-service-58f9c4966')
newrs = get_rs('cryptohost-cryptohost-service-74cc98d68c')

def summarize(rs, label):
    c = rs['spec']['template']['spec']['containers'][0]
    print(f"=== {label} ===")
    print("  image:", c.get('image'))
    print("  command:", c.get('command'))
    print("  args:", c.get('args'))
    print("  digest pinned:", '@sha256' in c.get('image',''))
    print("  revision:", rs['metadata']['annotations'].get('deployment.kubernetes.io/revision'))
    print("  imagePullSecrets:", [s['name'] for s in rs['spec']['template']['spec'].get('imagePullSecrets',[])])

summarize(healthy, 'HEALTHY 58f9c4966 (node.js works)')
summarize(newrs, 'NEW 74cc98d68c (crashes .NET SDK)')
