import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const scriptPath = fileURLToPath(import.meta.url);
const repoRoot = path.resolve(path.dirname(scriptPath), "..");
const registryPath = path.join(repoRoot, "registries", "isin_registry.json");
const artifactsDir = path.join(repoRoot, "artifacts");
const now = new Date();
const timestamp = now.toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "Z");
const instrumentTypes = new Set(["NCD", "BOND", "TREASURY_BILL"]);

function clean(value) {
  if (value === null || value === undefined) {
    return "";
  }
  return String(value).trim();
}

function firstNonEmpty(...values) {
  for (const value of values) {
    const normalized = clean(value);
    if (normalized) {
      return normalized;
    }
  }
  return "";
}

function buildSearchableIdentifiers(record) {
  const additional = record.additional_data || {};
  const current = record.searchable_identifiers || {};
  const depositReference = clean(record.deposit_reference);
  const listing = firstNonEmpty(current.listing, additional.listing);
  let clearstream = firstNonEmpty(
    current.clearstream,
    additional.clearstream,
    additional.clearstream_ref,
    additional.clearstream_reference,
  );
  let euroclear = firstNonEmpty(
    current.euroclear,
    additional.euroclear,
    additional.euroclear_ref,
  );

  if (!clearstream) {
    const upperListing = listing.toUpperCase();
    if (
      upperListing.includes("CLEARSTREAM") ||
      depositReference.startsWith("CLEARSTREAM-") ||
      depositReference.startsWith("CLR-")
    ) {
      clearstream = depositReference;
    }
  }

  if (!euroclear) {
    const upperListing = listing.toUpperCase();
    if (
      upperListing.includes("EUROCLEAR") ||
      depositReference.startsWith("EUROCLEAR-") ||
      depositReference.startsWith("ECL-")
    ) {
      euroclear = depositReference;
    }
  }

  let bloomberg = firstNonEmpty(
    current.bloomberg,
    additional.bloomberg,
    additional.bloomberg_ticker,
    additional.bloomberg_id,
  );
  if (!bloomberg && additional.bloomberg_registered) {
    bloomberg = clean(record.isin);
  }

  const identifiers = {
    isin: clean(record.isin),
    cusip: firstNonEmpty(current.cusip, additional.cusip),
    bloomberg,
    euroclear,
    clearstream,
    oin: firstNonEmpty(current.oin, additional.oin, additional.bloomberg_oin),
  };

  const optional = {
    listing,
    depository_code: firstNonEmpty(current.depository_code, additional.depository_code),
    anna_dsb: firstNonEmpty(
      current.anna_dsb,
      additional.anna_dsb,
      additional.anna_dsb_registered ? additional.anna_dsb_status : "",
    ),
  };

  for (const [key, value] of Object.entries(optional)) {
    if (value) {
      identifiers[key] = value;
    }
  }

  return identifiers;
}

function countFieldPresence(records, getter) {
  const counts = {
    isin: 0,
    cusip: 0,
    bloomberg: 0,
    euroclear: 0,
    clearstream: 0,
    oin: 0,
  };

  for (const record of records) {
    const source = getter(record);
    for (const key of Object.keys(counts)) {
      if (clean(source[key])) {
        counts[key] += 1;
      }
    }
  }

  return counts;
}

function toCsv(rows) {
  const headers = Object.keys(rows[0] || {});
  const lines = [headers.join(",")];
  for (const row of rows) {
    lines.push(
      headers
        .map((header) => {
          const value = clean(row[header]).replace(/"/g, '""');
          return /[",\n]/.test(value) ? `"${value}"` : value;
        })
        .join(","),
    );
  }
  return lines.join("\n");
}

const registry = JSON.parse(fs.readFileSync(registryPath, "utf8"));
const allRecords = Object.values(registry.isins || {});
let updatedRecords = 0;

for (const record of allRecords) {
  const normalized = buildSearchableIdentifiers(record);
  const current = record.searchable_identifiers || {};
  if (JSON.stringify(normalized) !== JSON.stringify(current)) {
    record.searchable_identifiers = normalized;
    updatedRecords += 1;
  }
}

registry.metadata = registry.metadata || {};
registry.metadata.last_updated = now.toISOString();
registry.metadata.total_isins = Object.keys(registry.isins || {}).length;
registry.metadata.searchability_backfill = {
  timestamp: now.toISOString(),
  updated_records: updatedRecords,
};
fs.writeFileSync(registryPath, `${JSON.stringify(registry, null, 2)}\n`, "utf8");

const filteredRecords = allRecords
  .filter((record) => instrumentTypes.has(clean(record.instrument_type).toUpperCase()))
  .sort((left, right) => clean(right.registration_timestamp).localeCompare(clean(left.registration_timestamp)));

const byType = {};
for (const record of filteredRecords) {
  const type = clean(record.instrument_type).toUpperCase() || "UNKNOWN";
  byType[type] = (byType[type] || 0) + 1;
}

const searchableCounts = countFieldPresence(filteredRecords, (record) => record.searchable_identifiers || {});
const additionalCounts = {
  bloomberg_registered: 0,
  euroclear_ref: 0,
  clearstream_ref: 0,
  listing: 0,
  searchable: 0,
};
for (const record of filteredRecords) {
  const additional = record.additional_data || {};
  for (const key of Object.keys(additionalCounts)) {
    if (additional[key]) {
      additionalCounts[key] += 1;
    }
  }
}

const unresolvedRecords = filteredRecords.filter((record) => {
  const ids = record.searchable_identifiers || {};
  return !clean(ids.bloomberg) || !clean(ids.euroclear) || !clean(ids.clearstream);
});

const proofPayload = {
  generated_at: now.toISOString(),
  registry_path: registryPath,
  summary: {
    updated_records: updatedRecords,
    total_filtered_records: filteredRecords.length,
    by_type: byType,
    searchable_identifier_presence: searchableCounts,
    additional_data_presence: additionalCounts,
    unresolved_provider_search_records: unresolvedRecords.length,
  },
  records: filteredRecords.map((record) => ({
    isin: clean(record.isin),
    instrument_type: clean(record.instrument_type),
    issuer: clean(record.issuer),
    holder: clean(record.holder),
    deposit_reference: clean(record.deposit_reference),
    status: clean(record.status),
    searchable_identifiers: record.searchable_identifiers || {},
    additional_data: {
      listing: clean((record.additional_data || {}).listing),
      bloomberg_registered: Boolean((record.additional_data || {}).bloomberg_registered),
      euroclear_ref: clean((record.additional_data || {}).euroclear_ref),
      clearstream_ref: clean((record.additional_data || {}).clearstream_ref),
      searchable: Boolean((record.additional_data || {}).searchable),
    },
  })),
};

const escalationRows = filteredRecords.map((record) => {
  const ids = record.searchable_identifiers || {};
  const missing = ["bloomberg", "euroclear", "clearstream", "oin"].filter((key) => !clean(ids[key]));
  const subject = `Searchability escalation: ${clean(record.isin)} ${clean(record.instrument_type)} ${clean(record.issuer)}`;
  const body = [
    `Please investigate searchability for instrument ${clean(record.isin)}.`,
    `Instrument type: ${clean(record.instrument_type)}`,
    `Issuer: ${clean(record.issuer)}`,
    `Holder: ${clean(record.holder)}`,
    `Deposit reference: ${clean(record.deposit_reference)}`,
    `Bloomberg: ${clean(ids.bloomberg) || "MISSING"}`,
    `Euroclear: ${clean(ids.euroclear) || "MISSING"}`,
    `Clearstream: ${clean(ids.clearstream) || "MISSING"}`,
    `OIN: ${clean(ids.oin) || "MISSING"}`,
    `SCBOPS is copied on our side. Add the requestor to cc before sending.`,
  ].join("\n");

  return {
    isin: clean(record.isin),
    instrument_type: clean(record.instrument_type),
    issuer: clean(record.issuer),
    holder: clean(record.holder),
    deposit_reference: clean(record.deposit_reference),
    bloomberg: clean(ids.bloomberg),
    euroclear: clean(ids.euroclear),
    clearstream: clean(ids.clearstream),
    oin: clean(ids.oin),
    escalation_required: missing.length ? "YES" : "NO",
    missing_identifiers: missing.join("|"),
    subject,
    cc: "SCBOPS|REQUESTOR",
    body,
  };
});

const proofMarkdown = [
  "# ISIN Registration Proof",
  "",
  `Generated: ${now.toISOString()}`,
  `Registry: ${registryPath}`,
  "",
  "## Summary",
  `- Updated registry records: ${updatedRecords}`,
  `- Total issued NCD/BOND/TREASURY_BILL records: ${filteredRecords.length}`,
  `- By type: ${Object.entries(byType).map(([key, value]) => `${key}=${value}`).join(", ")}`,
  `- Searchable identifiers present: isin=${searchableCounts.isin}, cusip=${searchableCounts.cusip}, bloomberg=${searchableCounts.bloomberg}, euroclear=${searchableCounts.euroclear}, clearstream=${searchableCounts.clearstream}, oin=${searchableCounts.oin}`,
  `- Additional data evidence present: bloomberg_registered=${additionalCounts.bloomberg_registered}, euroclear_ref=${additionalCounts.euroclear_ref}, clearstream_ref=${additionalCounts.clearstream_ref}, listing=${additionalCounts.listing}, searchable=${additionalCounts.searchable}`,
  `- Records still missing provider search identifiers after backfill: ${unresolvedRecords.length}`,
  "",
  "## Why Search Was Not Working",
  "- The central registry had provider references stored in additional_data but not indexed in searchable_identifiers.",
  "- Historical records therefore had ISIN and sometimes CUSIP, but usually no Bloomberg, Euroclear, Clearstream, or OIN key available for local search.",
  "- This backfill promoted the existing provider metadata into searchable_identifiers wherever evidence already existed. Records still unresolved do not have enough local provider evidence and need provider confirmation.",
  "",
  "## Recent Examples",
  ...filteredRecords.slice(0, 10).map((record) => {
    const ids = record.searchable_identifiers || {};
    return `- ${clean(record.isin)} | ${clean(record.instrument_type)} | ${clean(record.issuer)} | Bloomberg=${clean(ids.bloomberg) || "MISSING"} | Euroclear=${clean(ids.euroclear) || "MISSING"} | Clearstream=${clean(ids.clearstream) || "MISSING"}`;
  }),
  "",
  "## Output Files",
  `- Proof JSON: isin_registration_proof_${timestamp}.json`,
  `- Escalation CSV: isin_provider_escalation_${timestamp}.csv`,
  `- Escalation JSON: isin_provider_escalation_${timestamp}.json`,
].join("\n");

fs.mkdirSync(artifactsDir, { recursive: true });
const proofJsonPath = path.join(artifactsDir, `isin_registration_proof_${timestamp}.json`);
const proofMdPath = path.join(artifactsDir, `isin_registration_proof_${timestamp}.md`);
const escalationJsonPath = path.join(artifactsDir, `isin_provider_escalation_${timestamp}.json`);
const escalationCsvPath = path.join(artifactsDir, `isin_provider_escalation_${timestamp}.csv`);

fs.writeFileSync(proofJsonPath, `${JSON.stringify(proofPayload, null, 2)}\n`, "utf8");
fs.writeFileSync(proofMdPath, `${proofMarkdown}\n`, "utf8");
fs.writeFileSync(escalationJsonPath, `${JSON.stringify(escalationRows, null, 2)}\n`, "utf8");
fs.writeFileSync(escalationCsvPath, `${toCsv(escalationRows)}\n`, "utf8");

console.log(JSON.stringify({
  updated_records: updatedRecords,
  total_filtered_records: filteredRecords.length,
  unresolved_provider_search_records: unresolvedRecords.length,
  proof_json: proofJsonPath,
  proof_md: proofMdPath,
  escalation_json: escalationJsonPath,
  escalation_csv: escalationCsvPath,
}, null, 2));
