import yaml
with open('/app/boot-sequence.yaml') as f:
    cfg = yaml.safe_load(f)
for layer in cfg.get('layers', []):
    lnum = layer.get('layer', '?')
    lname = layer.get('name', '')
    if lnum in (3, 4, 8, 9):
        print(f"Layer {lnum}: {lname}")
        for svc in layer.get('services', []):
            ns = svc.get('namespace', 'MISSING')
            name = svc.get('name')
            deploy = svc.get('deployment_name', name)
            print(f"  {name:45s} ns={ns:20s} deploy={deploy}")
