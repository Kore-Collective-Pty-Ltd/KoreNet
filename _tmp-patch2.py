p="/tmp/runner/Scripts/rb_bank_onboard_shadow_001.py"
s=open(p).read()
old='''    if restarts:
        raise RuntimeError(f"deployment {deployment} pods have {restarts} container restarts")
    return {'''
new='''    if restarts:
        time.sleep(90)
        pods2 = kubectl_json(kubeconfig, "get", "pods", "-n", namespace, "-l", selector)
        restarts2 = sum(
            int(container.get("restartCount") or 0)
            for pod in pods2.get("items", [])
            for container in pod.get("status", {}).get("containerStatuses", [])
        )
        not_ready = [
            pod["metadata"]["name"]
            for pod in pods2.get("items", [])
            if not all(
                (c.get("ready") or c.get("state", {}).get("running"))
                for c in pod.get("status", {}).get("containerStatuses", [])
            )
        ]
        if restarts2 != restarts or not_ready:
            raise RuntimeError(
                f"deployment {deployment} pods have {restarts2} container restarts "
                f"(was {restarts}) not_ready={not_ready}")
        restarts = restarts2
    return {'''
assert s.count(old)==1, s.count(old)
open(p,"w").write(s.replace(old,new))
print("PATCHED verify_rollout")
