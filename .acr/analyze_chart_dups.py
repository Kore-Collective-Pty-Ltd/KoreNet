import os
import re
import yaml

CHARTS = {
    "banking": ["KORENET_API_URL", "LICK_HMAC_KEY", "JWT_SECRET_KEY", "KORENET_JWT_SECRET",
                "BANKING_INTERNAL_TOKEN", "BANKING_AUTHORIZED_EMAILS", "BANKING_WHITELISTED_IPS",
                "BANKING_PUBLIC_API_URL", "BANKING_MODULE_URL", "KORENET_SERVICE_SECRET", "KORENET_SERVICE_KEY"],
    "customer-portal": ["JWT_SECRET_KEY", "LICK_HMAC_KEY", "JWT__SecretKey"],
    "korenet-api": ["ConnectionStrings__Redis", "Redis__ConnectionString", "REDIS_CONNECTION_STRING",
                    "FnbApi__BaseUrl", "StandardBankApi__BaseUrl", "FnbApi__ClientId", "FnbApi__ClientSecret"],
    "korevault-master": ["ConnectionStrings__FabricDb", "HMAC_KEY"],
    "superadmin-dashboard": ["KORENET_JWT_SECRET", "AUTH_SESSION_SECRET"],
    "wise": ["AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET"],
}
BASE = "Infrastructure/helm/KoreNet-umbrella/charts"

for chart, keys in CHARTS.items():
    dep = os.path.join(BASE, chart, "templates", "deployment.yaml")
    val = os.path.join(BASE, chart, "values.yaml")
    tmpl_txt = open(dep, encoding="utf-8").read() if os.path.exists(dep) else ""
    # hardcoded env names in template: lines like "- name: X" (not via toYaml)
    tmpl_names = re.findall(r"-\s*name:\s*([A-Za-z0-9_]+)", tmpl_txt)
    tmpl_count = {k: tmpl_names.count(k) for k in keys}
    val_count = {k: 0 for k in keys}
    if os.path.exists(val):
        try:
            vy = yaml.safe_load(open(val, encoding="utf-8")) or {}
            for e in (vy.get("env") or []):
                if isinstance(e, dict) and e.get("name") in val_count:
                    val_count[e["name"]] += 1
        except Exception as ex:
            print(f"[{chart}] values parse error: {ex}")
    print(f"\n=== {chart} ===")
    for k in keys:
        print(f"  {k:32} template={tmpl_count.get(k,0)}  values.env={val_count.get(k,0)}")
