import subprocess, json, sys

def get_run_image(run_id):
    r = subprocess.run(
        f'az acr task list-runs --registry korenetsacr --run-id {run_id} -o json',
        shell=True, capture_output=True, encoding='utf-8', errors='replace'
    )
    try:
        data = json.loads(r.stdout)
        if data:
            imgs = data[0].get('outputImages', [])
            if imgs:
                repo = imgs[0].get('repository','?')
                tags = imgs[0].get('tags', [])
                return f"{repo}:{','.join(tags)}"
    except:
        pass
    return '?'

def get_error_lines(run_id):
    r = subprocess.run(
        f'az acr task logs --registry korenetsacr --run-id {run_id}',
        shell=True, capture_output=True, encoding='utf-8', errors='replace'
    )
    lines = (r.stdout + r.stderr).splitlines()
    errors = [l.strip() for l in lines if any(k in l for k in ['error CS', 'ModuleNotFoundError', 'ImportError', 'No module', 'COPY failed', 'not found', 'Run ID:', 'failed after'])]
    return errors[-3:] if errors else lines[-3:]

failed = ['df290','df292','df298','df29a','df29b','df29c','df29e','df29g','df29h']
for rid in failed:
    img = get_run_image(rid)
    errs = get_error_lines(rid)
    print(f"\n=== {rid} | {img} ===")
    for e in errs:
        print(f"  {e}")
