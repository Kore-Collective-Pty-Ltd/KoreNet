import pathlib

import yaml

ROOT = pathlib.Path(r"C:\Users\BryanMaiden\KoreNet-src")
tiers = yaml.safe_load(
    (ROOT / "config/fleet/universal-chain-tiers.omegafinal.yaml").read_text(
        encoding="utf-8"
    )
)
tier3 = set(tiers["tiers"]["tier3"]["chains"])
vnames = {c.replace("_", "-") + "-validator" for c in tier3}
cnames = {c.replace("_", "-") + "-core" for c in tier3}
print("tier3 chains:", len(tier3))

base = ROOT / "Infrastructure/blockchain/rendered/tiered-fleet"
outdir = base / "tier3-only"
outdir.mkdir(exist_ok=True)


def chain_of(d):
    labels = d.get("metadata", {}).get("labels", {})
    if labels.get("chain"):
        return labels["chain"]
    sel = d.get("spec", {}).get("selector", {}).get("matchLabels", {})
    return sel.get("chain", "")


for region in ["eastus2", "japaneast", "australiaeast"]:
    for kind, names in [("validators", vnames), ("core", cnames)]:
        src = base / f"{kind}-{region}.yaml"
        docs = [d for d in yaml.safe_load_all(src.read_text(encoding="utf-8")) if d]
        keep = []
        for d in docs:
            name = d["metadata"].get("name", "")
            ch = chain_of(d)
            if (
                ch in tier3
                or name in names
                or d["kind"] in ("Namespace", "ServiceAccount")
                or name == "universal-mainnet-catalog"
            ):
                keep.append(d)
        out = outdir / f"{kind}-{region}-tier3.yaml"
        out.write_text(
            "\n---\n".join(yaml.safe_dump(d, sort_keys=False) for d in keep),
            encoding="utf-8",
        )
        from collections import Counter

        print(out.name, len(keep), dict(Counter(d["kind"] for d in keep)))

for region in ["eastus2", "japaneast", "australiaeast"]:
    (outdir / f"delete-{region}.txt").write_text(
        "DEPLOY\n"
        + "\n".join(sorted(vnames))
        + "\nSTS\n"
        + "\n".join(sorted(cnames))
        + "\n",
        encoding="utf-8",
    )
print("done")
