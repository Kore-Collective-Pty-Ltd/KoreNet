import re

# Type A: key present in BOTH template (hardcoded, wins) and .Values.env -> remove from values.env
TYPE_A = {
    "banking": ["KORENET_API_URL", "LICK_HMAC_KEY", "JWT_SECRET_KEY", "KORENET_JWT_SECRET",
                "BANKING_INTERNAL_TOKEN", "BANKING_AUTHORIZED_EMAILS", "BANKING_WHITELISTED_IPS",
                "BANKING_PUBLIC_API_URL", "BANKING_MODULE_URL", "KORENET_SERVICE_SECRET", "KORENET_SERVICE_KEY"],
    "customer-portal": ["JWT_SECRET_KEY", "LICK_HMAC_KEY"],
    "korenet-api": ["ConnectionStrings__Redis", "Redis__ConnectionString", "REDIS_CONNECTION_STRING",
                    "FnbApi__BaseUrl", "StandardBankApi__BaseUrl"],
    "korevault-master": ["ConnectionStrings__FabricDb", "HMAC_KEY"],
    "superadmin-dashboard": ["KORENET_JWT_SECRET", "AUTH_SESSION_SECRET"],
    "wise": ["AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET"],
}
BASE = "Infrastructure/helm/KoreNet-umbrella/charts"


def remove_env_keys(path, keys):
    lines = open(path, encoding="utf-8").read().split("\n")
    out, removed = [], []
    in_env = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if not in_env and re.match(r"^env:\s*$", line):
            in_env = True
            out.append(line); i += 1
            continue
        if in_env:
            # end of top-level env block: non-blank, non-indented, non-list line
            if line and not line[0].isspace():
                in_env = False
                out.append(line); i += 1
                continue
            m = re.match(r"^(\s*)-\s*name:\s*(\S+)\s*$", line)
            if m:
                base = len(m.group(1))
                key = m.group(2).strip().strip('"').strip("'")
                if key in keys:
                    removed.append(key)
                    i += 1
                    while i < len(lines):
                        nx = lines[i]
                        if nx.strip() == "":
                            i += 1
                            continue
                        nind = len(nx) - len(nx.lstrip())
                        if nind <= base:
                            break
                        i += 1
                    continue
            out.append(line); i += 1
            continue
        out.append(line); i += 1
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out))
    return removed


for chart, keys in TYPE_A.items():
    p = f"{BASE}/{chart}/values.yaml"
    removed = remove_env_keys(p, set(keys))
    missing = sorted(set(keys) - set(removed))
    print(f"{chart}: removed {sorted(set(removed))}" + (f"  MISSING={missing}" if missing else ""))
