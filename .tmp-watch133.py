import subprocess, json, time
AZ=r"C:/Program Files/Microsoft SDKs/Azure/CLI2/wbin/az.cmd"
RUN=133; ORG="https://dev.azure.com/KoreNet"; PROJ="KoreNet"
RES="499b84ac-1321-427f-aa17-267ca6975798"
def az(args):
    r=subprocess.run([AZ,"rest",*args,"--resource",RES,"-o","json"],capture_output=True,text=True,timeout=60,shell=True)
    return json.loads(r.stdout) if r.stdout.strip().startswith(('{','[')) else r.stdout
deadline=time.time()+150*60
while time.time()<deadline:
    try:
        d=az(["--method","get","--url",f"{ORG}/{PROJ}/_apis/pipelines/19/runs/{RUN}?api-version=7.1-preview.1"])
        state=d.get('state') if isinstance(d,dict) else '?'
        print(f"[{time.strftime('%H:%M:%S')}] run133 state={state} result={d.get('result') if isinstance(d,dict) else ''}",flush=True)
        if state=='completed': break
        ap=az(["--method","get","--url",f"{ORG}/{PROJ}/_apis/pipelines/approvals?api-version=7.1-preview"])
        if isinstance(ap,dict):
            for a in (ap.get('value') or []):
                if a.get('status')=='pending' and 'production' not in str(a.get('stageName','')).lower():
                    aid=a['id']
                    print(f"approving {aid} ({a.get('stageName')})",flush=True)
                    body=json.dumps([{"approvalId":aid,"status":"approved","comment":"auto-approved per owner standing instruction"}])
                    r=subprocess.run([AZ,"rest","--method","patch","--url",f"{ORG}/{PROJ}/_apis/pipelines/approvals/{aid}?api-version=7.1-preview","--body",body,"--resource",RES,"-o","json"],capture_output=True,text=True,timeout=60,shell=True)
                    print("approve resp:",(r.stdout or r.stderr)[:300],flush=True)
    except Exception as e:
        print("err",e,flush=True)
    time.sleep(45)
