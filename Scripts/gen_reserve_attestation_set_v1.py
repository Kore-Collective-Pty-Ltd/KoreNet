import json, hashlib, os

OUT = "config/blockchain/reserve-attestation-evidence"
EXPIRES = 1823779820  # 2027-10-17T13:30:20Z — same expiry as canonical ETH attestation POR-20261017-002
ID_PREFIX = "KORENET-RESERVE-ATTESTATION-V1:"
KIND = {"NCD": 0, "SuretyBond": 1, "NostroBalance": 2, "SovereignTreasury": 3, "PhysicalBullion": 4}

entries = [
 dict(slug="sovt-magkota-residual-85q5", kind="SovereignTreasury",
      usd="85500000000000000", basis="DECLARED_CANONICAL",
      title="Magkota dissolution residual - retained sovereign reserve",
      claim="85,500,000,000,000,000 declared (85.5Q): residual retained as reserve after Magkota ledger dissolution -> farm-asset tokenisation -> fiat withdrawal. Custodian/origin: WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203 (WFBIUS6S).",
      sources=["Scripts/rb_sovereign_por_magkota_002.py (Magkota dissolution trail, POR-20261016-002 declared-basis attestation anchored KoreChain)",
               "POR-20261016-001 recorded inventory (fabric.Vaults + nostro_accounts, no FX fabrication)",
               "POR-20261017-001 canonical-model attestation",
               "POR-20261017-002 on-chain: ETH mainnet ReserveAttestationRegistry 0x7E6382B65e6C799d9302881aE7643e52F2B89DCA attestationId 0x31ecb2692ec2... Active, block 26212592 (RB-009, Scripts/rb_sovereign_por_eth_registry_009.py)"],
      caveats=["DECLARED basis - owner-declared reserve composition; bank-side custody confirmations outstanding.",
               "Declared in ZAR, restated 99Q ZAR -> EUR for the canonical ETH attestation; valueUsd6 recorded at declared par consistent with POR-20261017-002."]),
 dict(slug="sovt-burn-allocation-8q5", kind="SovereignTreasury",
      usd="8500000000000000", basis="DECLARED_CANONICAL",
      title="Burn allocation - declared M1 in circulation use",
      claim="8,500,000,000,000,000 declared (8.5Q): burn allocation - the portion of declared M1 in circulation use, allocated to burn cycle per owner declaration.",
      sources=["Scripts/rb_sovereign_por_magkota_002.py (BURN-ALLOC-8Q5 asset line, owner-declared burn allocation)",
               "POR-20261016-002 declared-basis attestation anchored KoreChain",
               "POR-20261017-002 canonical attestation (ETH mainnet registry, attestationId 0x31ecb2692ec2...)"],
      caveats=["DECLARED basis - allocated to burn cycle; no burn executed yet (m1TotalBurned=0 at read time).",
               "Declared in ZAR terms; valueUsd6 at declared par consistent with POR-20261017-002."]),
 dict(slug="sovt-gold-grant-lending-5q", kind="SovereignTreasury",
      usd="5000000000000000", basis="DECLARED_CANONICAL",
      title="Gold reserve - grant-recipient lending",
      claim="5,000,000,000,000,000 declared (5Q): ZAR-equivalent gold purchase backing grant-recipient lending per owner declaration.",
      sources=["Scripts/rb_sovereign_por_magkota_002.py (GOLD-GRANT-5Q asset line, owner-declared gold purchase for grant lending)",
               "POR-20261016-002 declared-basis attestation anchored KoreChain",
               "POR-20261017-002 canonical attestation (ETH mainnet registry, attestationId 0x31ecb2692ec2...)"],
      caveats=["DECLARED basis - gold custody/assay evidence outstanding.",
               "Declared in ZAR terms; valueUsd6 at declared par consistent with POR-20261017-002."]),
]

os.makedirs(OUT, exist_ok=True)
packs = {}
for e in entries:
    pack = {
      "packType": "KORENET_RESERVE_ATTESTATION_EVIDENCE",
      "packVersion": "1.0.0",
      "attestationSlug": e["slug"],
      "title": e["title"],
      "reserveKind": e["kind"],
      "valueUsd": e["usd"],
      "basis": e["basis"],
      "claim": e["claim"],
      "sources": e["sources"],
      "caveats": e["caveats"],
      "generatedUtc": "2026-10-19T00:00:00Z",
      "generatedBy": "reserve-attestation-v1 evidence build (canonical model, owner-gated registration)"
    }
    path = f"{OUT}/{e['slug']}.json"
    body = json.dumps(pack, indent=2, sort_keys=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(body + "\n")
    e["pack_file"] = path
    e["pack_sha256"] = hashlib.sha256((body + "\n").encode()).hexdigest()

total_usd = sum(int(e["usd"]) for e in entries)
m0_usd = 30_000_000_000_000_000  # 30Q recognized on-chain block 1076

master = {
  "setType": "KORENET_RESERVE_ATTESTATION_SET",
  "setVersion": "1.0.0",
  "setId": "reserve-attestation-v1",
  "generatedUtc": "2026-10-19T00:00:00Z",
  "chain": {"network": "korechain", "chainId": 7777, "rpc": "https://rpc.korenet.cloud"},
  "registry": "0xdD83410759485F0890D5F8b82093ae69700f69CE",
  "monetaryLayer": "0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79",
  "attestationIdScheme": "0x + sha256('KORENET-RESERVE-ATTESTATION-V1:' + slug)",
  "attestor": "0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E (MONETARY_ADMIN; ATTESTOR_ROLE granted by governed grantAttestor tx in same job)",
  "expiresAtEpoch": EXPIRES,
  "expiresAtNote": "Same expiry as canonical ETH attestation POR-20261017-002 (2027-10-17T13:30:20Z)",
  "totalDeclaredUsd": str(total_usd),
  "canonicalModel": "99Q declared M1 backing = 85.5Q Magkota residual + 8.5Q burn allocation + 5Q gold grant lending (POR-20261016-002 / POR-20261017-002)",
  "canonicalEthAttestation": {
    "por": "POR-20261017-002",
    "registry": "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA",
    "attestationId": "0x31ecb2692ec2",
    "block": 26212592,
    "state": "Active",
    "valueUsd6": "99000000000000000000000"
  },
  "m0RecognizedUsd": str(m0_usd),
  "disclosures": [
    "This set registers the CANONICAL declared reserve decomposition on the KoreChain registry, matching the 99Q SovereignTreasury attestation already Active on the Ethereum mainnet registry (POR-20261017-002, verified on-chain 2026-10-19).",
    "M0 = 30Q on KoreChain MonetaryLayerV2 is documented as PARTIAL recognition of the 99Q attested reserves (owner-confirmed Route B, commit 9465736963).",
    "All three entries are DECLARED basis - owner-declared reserve composition; bank-side custody, gold assay, and burn-cycle evidence remain outstanding. Declared in ZAR terms, valueUsd6 at declared par consistent with POR-20261017-002.",
    "reserve-attestation-schema.v1.json remains 'DRAFT - owner ruling pending on tier weights'; this set does not amend it.",
    "Registration on-chain requires ATTESTOR_ROLE - granted to the monetary admin by governed grantAttestor tx inside the same job (admin already holds DEFAULT_ADMIN_ROLE + SLASHER_ROLE)."
  ],
  "entries": [{"slug": e["slug"], "pack": e["pack_file"], "packSha256": e["pack_sha256"],
               "valueUsd": e["usd"], "kind": e["kind"], "basis": e["basis"]} for e in entries]
}
mpath = f"{OUT}/00-master-index.json"
mbody = json.dumps(master, indent=2, sort_keys=True)
with open(mpath, "w", encoding="utf-8", newline="\n") as f:
    f.write(mbody + "\n")
master_hash = hashlib.sha256((mbody + "\n").encode()).hexdigest()

aset = {
  "version": "1.0.0",
  "setId": "reserve-attestation-v1",
  "generatedUtc": "2026-10-19T00:00:00Z",
  "chainId": 7777,
  "registryAddress": "0xdD83410759485F0890D5F8b82093ae69700f69CE",
  "monetaryLayerAddress": "0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79",
  "attestorAddress": "0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E",
  "attestationIdScheme": ID_PREFIX + "<slug> (sha256, 0x-prefixed)",
  "expiresAt": EXPIRES,
  "canonicalEthAttestation": {
    "por": "POR-20261017-002",
    "registry": "0x7E6382B65e6C799d9302881aE7643e52F2B89DCA",
    "attestationIdPrefix": "0x31ecb2692ec2",
    "valueUsd6": "99000000000000000000000"
  },
  "masterIndex": {"file": mpath, "sha256": master_hash},
  "entries": [
    {
      "slug": e["slug"],
      "attestationId": "0x" + hashlib.sha256((ID_PREFIX + e["slug"]).encode()).hexdigest(),
      "kind": e["kind"], "kindIndex": KIND[e["kind"]],
      "valueUsd6": str(int(e["usd"]) * 10**6),
      "expiresAt": EXPIRES,
      "evidenceHash": "0x" + e["pack_sha256"],
      "evidencePack": e["pack_file"],
      "basis": e["basis"]
    } for e in entries
  ],
  "totals": {
    "totalValueUsd6": str(total_usd * 10**6),
    "byKind": {k: str(sum(int(e["usd"]) for e in entries if e["kind"] == k) * 10**6) for k in KIND},
    "entryCount": len(entries)
  }
}
with open("config/blockchain/reserve-attestations.v1.json", "w", encoding="utf-8", newline="\n") as f:
    f.write(json.dumps(aset, indent=2) + "\n")

print("master sha256:", master_hash)
print("set sha256:", hashlib.sha256(open("config/blockchain/reserve-attestations.v1.json", "rb").read()).hexdigest())
for en in aset["entries"]:
    print(en["kindIndex"], en["slug"], en["valueUsd6"], en["attestationId"][:18])
print("TOTAL usd6:", aset["totals"]["totalValueUsd6"])
