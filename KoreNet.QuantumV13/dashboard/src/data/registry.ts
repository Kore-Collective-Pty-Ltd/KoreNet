import type { BankRecord } from "../types";

// Normalized view of spec/korenet-master-file-v13.json — regional shapes
// flattened into one schema with rails as {type, code} pairs.
export const BANKS: BankRecord[] = [
  {
    name: "JPMorgan Chase",
    swift: "CHASUS33",
    region: "northAmerica",
    country: "usa",
    koreVaultId: "JPM-QVAULT-001",
    rails: [{ type: "routingNumber", code: "021000021" }],
    integrationDate: "2023-06-01",
  },
  {
    name: "Bank of America",
    swift: "BOFAUS3N",
    region: "northAmerica",
    country: "usa",
    koreVaultId: "BOA-QVAULT-002",
    rails: [{ type: "routingNumber", code: "026009593" }],
  },
  {
    name: "Royal Bank of Canada",
    swift: "ROYCCAT2",
    region: "northAmerica",
    country: "canada",
    koreVaultId: "RBC-QVAULT-003",
    rails: [{ type: "routingNumber", code: "000300002" }],
  },
  {
    name: "HSBC UK",
    swift: "HBUKGB4B",
    region: "europe",
    koreVaultId: "HSBC-UK-QV",
    rails: [{ type: "iban", code: "GB" }],
  },
  {
    name: "Deutsche Bank",
    swift: "DEUTDEFF",
    region: "europe",
    koreVaultId: "DB-QV-EUR",
    rails: [{ type: "iban", code: "DE" }],
  },
  {
    name: "Industrial and Commercial Bank of China",
    swift: "ICBKCNBJ",
    region: "asia",
    koreVaultId: "ICBC-QV-CNY",
    rails: [{ type: "cips", code: "CIPS1001" }],
  },
  {
    name: "Metrobank Philippines",
    swift: "MBTCPHMM",
    region: "asia",
    koreVaultId: "MBTC-QV-PHP",
    rails: [{ type: "pesonet", code: "MBTC-PH-01" }],
  },
  {
    name: "Emirates NBD",
    swift: "EBILAEAD",
    region: "middleEast",
    koreVaultId: "ENBD-QV-AED",
    rails: [{ type: "iban", code: "AE" }],
  },
  {
    name: "Standard Bank South Africa",
    swift: "SBZAZAJJ",
    region: "africa",
    koreVaultId: "STANZA-QV",
    rails: [{ type: "iban", code: "ZA" }],
  },
  {
    name: "Itaú Unibanco",
    swift: "ITAUBRSP",
    region: "latinAmerica",
    koreVaultId: "ITAU-QV-BRL",
    rails: [{ type: "pix", code: "ITAU-BR-01" }],
  },
];

export const REGION_LABELS: Record<string, string> = {
  northAmerica: "North America",
  europe: "Europe",
  asia: "Asia",
  middleEast: "Middle East",
  africa: "Africa",
  latinAmerica: "Latin America",
};

// Known destination accounts offered in the simulator (plus free-text).
export const KNOWN_ACCOUNTS: { id: string; label: string }[] = [
  { id: "BW-MAIDEN", label: "BW Maiden" },
  { id: "KORECOLLECTIVE-KORECHAIN", label: "KoreCollective KoreChain" },
  { id: "LARA-LAVI", label: "Lara Lavi" },
  { id: "MEDIA-LAW-GROUP", label: "Media Law Group" },
];

// Real vaults in the fabric-data store (the simulated *-QVAULT-* ids do NOT
// resolve — GetBalanceAsync throws on unknown ids). Discovered via repo
// manifests; keep synced with the live vault inventory.
export const KNOWN_VAULTS: { id: string; label: string }[] = [
  { id: "KORE-VLT-INFINITY-F41C8DB1", label: "KORE-VLT-INFINITY (primary)" },
  { id: "KORE-VLT-BOFA-MLG-IOLTA", label: "BoA — Media Law Group IOLTA" },
  { id: "KORE-VLT-WF-MLG-IOLTA", label: "Wells Fargo — Media Law Group IOLTA" },
  { id: "KORE-VLT-EIB-KHADIJA-20251226", label: "EIB — Khadija" },
];

export const DECLARED_STATS = {
  integratedBanks: 45328,
  totalValueLocked: "$19.1T",
  protocol: "KoreNet Quantum Routing v3",
  collateralRatio: "105%",
  feeBps: "0.001%",
};
