import yaml, glob, sys

collisions = []
for f in sorted(glob.glob('charts/*/values.yaml')):
    try:
        d = yaml.safe_load(open(f).read())
        env = d.get('env', [])
        if not isinstance(env, list):
            continue
        for i, e in enumerate(env):
            if not isinstance(e, dict):
                continue
            has_value = 'value' in e and e.get('value') not in (None, '')
            has_vf = 'valueFrom' in e
            if has_value and has_vf:
                collisions.append(
                    f"{f}  env[{i}]  name={e.get('name')}  value={str(e.get('value'))[:60]}"
                )
    except Exception as ex:
        print(f'ERROR: {f}: {ex}', file=sys.stderr)

print(f'Found {len(collisions)} collisions:')
for c in collisions:
    print(c)
