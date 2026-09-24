import json, subprocess
NS="default"
deps=["controlcenter-frontend","fabric-data","korenet-spot-commodity-exchange","bitcoin-node"]
for d in deps:
    j=json.loads(subprocess.run(["kubectl","get","deploy",d,"-n",NS,"-o","json"],capture_output=True,text=True).stdout)
    inl=0
    for c in j["spec"]["template"]["spec"].get("containers",[])+j["spec"]["template"]["spec"].get("initContainers",[]):
        inl+=sum(1 for e in c.get("env",[]) if "korenetprog.postgres" in (e.get("value") or "") and "Password=" in (e.get("value") or ""))
    st=j.get("status",{})
    print(f"{d}: still_inline={inl} ready={st.get('readyReplicas',0)}/{st.get('replicas',0)} updated={st.get('updatedReplicas',0)}")
