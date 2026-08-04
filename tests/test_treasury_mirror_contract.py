from __future__ import annotations
import ast
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1]
TOS_DEPLOYMENT=ROOT/"deploy"/"omega10"/"treasury-os"/"k8s.yaml"
PUBLIC_INGRESS=ROOT/"deploy"/"omega10"/"treasury-os"/"treasury-host-ingress.yaml"
def _documents(path:Path)->list[dict]:return [d for d in yaml.safe_load_all(path.read_text(encoding="utf-8")) if isinstance(d,dict)]
def test_tos_reads_cluster_local_mirror_with_production_auth_enforced():
 config=next(d for d in _documents(TOS_DEPLOYMENT) if d.get("kind")=="ConfigMap")["data"]
 assert config["TOS_TREASURY_API_BASE_URL"]=="http://koretreasury.default.svc.cluster.local";assert config["TOS_TREASURY_SNAPSHOT_PATH"]=="/api/v1/treasury-mirror/snapshot";assert config["TOS_AUTH_ENFORCE"]=="true"
def test_public_host_routes_only_authenticated_tos_api():
 ingress=_documents(PUBLIC_INGRESS)[0];rule=ingress["spec"]["rules"][0];paths=rule["http"]["paths"]
 assert rule["host"]=="treasury.korenet.cloud";assert [p["path"] for p in paths]==["/api/v1/tos"];assert paths[0]["backend"]["service"]["name"]=="omega10-treasury-os"
def test_treasury_services_have_no_runbook_execution_call():
 source_files=[ROOT/"services"/"koretreasury"/"app.py",ROOT/"services"/"koretreasury"/"mirror.py",ROOT/"services"/"omega10"/"treasury-os"/"tos"/"runbooks.py"];called=set();imported=set()
 for f in source_files:
  tree=ast.parse(f.read_text(encoding="utf-8"))
  for n in ast.walk(tree):
   if isinstance(n,ast.Call):called.add(n.func.id if isinstance(n.func,ast.Name) else n.func.attr if isinstance(n.func,ast.Attribute) else "")
   elif isinstance(n,ast.ImportFrom):imported.update(a.name for a in n.names)
 assert "runbooks_execute" not in called;assert "runbooks_execute" not in imported
