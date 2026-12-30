import { createHash } from 'node:crypto';

const PROGRAM = 'KOREONE_GLOBAL_BLACK_WE';
const MAX_ROWS = 100;
type Obj = Record<string, unknown>;
type Field = 'label' | 'code' | 'count' | 'flag' | 'bin';
type Source = { sql: string; params: string[]; fields: Record<string, Field> };

export const CARD_REGISTRY_TOOLS = {
  'cards.issuers.list': 'List programme-scoped internal issuer registrations and conflicting processor-side issuer declarations; not signed issuer authority.',
  'cards.binSponsors.list': 'List programme-linked masked BIN routing and credential candidates; not a scheme assignment or sponsorship attestation.',
  'cards.associations.list': 'List programme-linked network registration metadata, credential evidence and gate posture; not association membership or ICA verification.',
  'cards.processors.list': 'List programme-scoped internal processor registrations and credential evidence; not certification or production activation.',
} as const;
export type CardRegistryTool = keyof typeof CARD_REGISTRY_TOOLS;

// All SQL is server-owned, parameterized, bounded, and only selects non-cardholder
// aggregate metadata. Never select PAN, tokens, CVV, keys, signatures, raw JSON,
// audit trails, callback URLs, individual card IDs, or contract contents.
const sources = {
  issuerRegistrations: {
    sql: `SELECT TOP (101) i.IssuerName AS issuer,i.Network AS network,i.RegistrationStatus AS status,COUNT_BIG(*) AS recordCount
FROM fabric.CardIssuerRegistrations i
WHERE EXISTS (SELECT 1 FROM fabric.IssuerProcessorRegistrations p WHERE p.CardId=i.CardId AND p.ProgramCode=@p1)
GROUP BY i.IssuerName,i.Network,i.RegistrationStatus ORDER BY issuer,network,status`,
    params: [PROGRAM], fields: { issuer:'label', network:'label', status:'code', recordCount:'count' }
  },
  processorRegistrations: {
    sql: `SELECT TOP (101) IssuerName AS issuer,ProcessorName AS processor,Network AS network,ProductTier AS productTier,RegistrationStatus AS status,COUNT_BIG(*) AS recordCount
FROM fabric.IssuerProcessorRegistrations WHERE ProgramCode=@p1
GROUP BY IssuerName,ProcessorName,Network,ProductTier,RegistrationStatus ORDER BY issuer,processor,network,productTier,status`,
    params: [PROGRAM], fields: { issuer:'label', processor:'label', network:'label', productTier:'code', status:'code', recordCount:'count' }
  },
  networkRegistrations: {
    sql: `SELECT TOP (101) n.Network AS network,n.RegistrationStatus AS status,COUNT_BIG(*) AS recordCount
FROM fabric.CardNetworkRegistrations n
WHERE EXISTS (SELECT 1 FROM fabric.IssuerProcessorRegistrations p WHERE p.CardId=n.CardId AND p.ProgramCode=@p1)
GROUP BY n.Network,n.RegistrationStatus ORDER BY network,status`,
    params: [PROGRAM], fields: { network:'label', status:'code', recordCount:'count' }
  },
  binRouting: {
    sql: `SELECT TOP (101) LEFT(r.Bin,6) AS binPrefix,r.RoutingStatus AS status,COUNT_BIG(*) AS recordCount
FROM fabric.MastercardNetworkRouting r
WHERE EXISTS (SELECT 1 FROM fabric.IssuerProcessorRegistrations p WHERE p.CardId=r.CardId AND p.ProgramCode=@p1)
GROUP BY LEFT(r.Bin,6),r.RoutingStatus ORDER BY binPrefix,status`,
    params: [PROGRAM], fields: { binPrefix:'bin', status:'code', recordCount:'count' }
  },
  binCredentialCandidates: {
    sql: `SELECT TOP (101) LEFT(b.bin_number,6) AS binPrefix,b.network AS network,b.issuer_name AS issuer,b.product_category AS productTier,b.is_active AS isActive,
CASE WHEN b.issuer_ica IS NULL OR LEN(LTRIM(RTRIM(b.issuer_ica)))=0 THEN 0 ELSE 1 END AS hasIca,
COUNT_BIG(*) AS recordCount FROM fabric.card_network_bins b
WHERE EXISTS (SELECT 1 FROM fabric.MastercardNetworkRouting r JOIN fabric.IssuerProcessorRegistrations p ON p.CardId=r.CardId
WHERE p.ProgramCode=@p1 AND LEFT(r.Bin,6)=LEFT(b.bin_number,6))
GROUP BY LEFT(b.bin_number,6),b.network,b.issuer_name,b.product_category,b.is_active,
CASE WHEN b.issuer_ica IS NULL OR LEN(LTRIM(RTRIM(b.issuer_ica)))=0 THEN 0 ELSE 1 END
ORDER BY binPrefix,network,issuer,productTier,isActive,hasIca`,
    params: [PROGRAM], fields: { binPrefix:'bin', network:'label', issuer:'label', productTier:'code', isActive:'flag', hasIca:'flag', recordCount:'count' }
  },
  credentialRegistry: {
    sql: `SELECT TOP (101) entity_id AS entityId,credential_type AS credentialType,issuing_authority AS authority,is_active AS isActive,COUNT_BIG(*) AS recordCount
FROM fabric.credential_registry WHERE entity_id=@p1 AND (credential_type LIKE 'card%' OR credential_type LIKE '%association%' OR credential_type LIKE '%issuer%' OR credential_type LIKE '%sponsor%')
GROUP BY entity_id,credential_type,issuing_authority,is_active ORDER BY entityId,credentialType,authority,isActive`,
    params: ['KOREONE'], fields: { entityId:'code', credentialType:'code', authority:'label', isActive:'flag', recordCount:'count' }
  },
  programmeGate: {
    sql: `SELECT TOP (101) gate_kind AS gateKind,readiness_status AS readinessStatus,production_status AS productionStatus,approval_state AS approvalState,execution_state AS executionState
FROM teams.card_program_gate WHERE program_id=@p1 ORDER BY gateKind`,
    params: [PROGRAM], fields: { gateKind:'code', readinessStatus:'code', productionStatus:'code', approvalState:'code', executionState:'code' }
  },
  programmeEvidence: {
    sql: `SELECT TOP (101) gate_kind AS gateKind,requirement_code AS requirementCode,outcome AS outcome,
CASE WHEN evidence_sha256 IS NULL THEN 0 ELSE 1 END AS hasEvidenceDigest,COUNT_BIG(*) AS recordCount
FROM teams.card_program_evidence WHERE program_id=@p1 AND superseded_at IS NULL
GROUP BY gate_kind,requirement_code,outcome,CASE WHEN evidence_sha256 IS NULL THEN 0 ELSE 1 END ORDER BY gateKind,requirementCode,outcome,hasEvidenceDigest`,
    params: [PROGRAM], fields: { gateKind:'code', requirementCode:'code', outcome:'code', hasEvidenceDigest:'flag', recordCount:'count' }
  }
} satisfies Record<string, Source>;
type SourceName = keyof typeof sources;
const domains: Record<CardRegistryTool, SourceName[]> = {
  'cards.issuers.list': ['issuerRegistrations','processorRegistrations','credentialRegistry','programmeGate','programmeEvidence'],
  'cards.binSponsors.list': ['binRouting','binCredentialCandidates','credentialRegistry','programmeGate','programmeEvidence'],
  'cards.associations.list': ['networkRegistrations','binCredentialCandidates','credentialRegistry','programmeGate','programmeEvidence'],
  'cards.processors.list': ['processorRegistrations','credentialRegistry','programmeGate','programmeEvidence'],
};

export function requireCardRegistryRead(caller: { authenticationMethod: string; verifiedClaims?: Obj } | undefined, tenant: string | undefined): void {
  const claims = caller?.verifiedClaims;
  if (caller?.authenticationMethod !== 'entra-oauth' || !tenant || !claims || claims.tid !== tenant ||
      typeof claims.oid !== 'string' || !claims.oid ||
      typeof claims.scp !== 'string' || !claims.scp.split(/\s+/).includes('KoreNet.Read')) {
    throw new Error('CARD_REGISTRY_DELEGATED_READ_REQUIRED');
  }
}
function object(value: unknown): Obj {
  if (typeof value !== 'object' || !value || Array.isArray(value)) throw new Error('INVALID_REGISTRY_RESPONSE');
  return value as Obj;
}
function safeField(value: unknown, field: Field): unknown {
  if (value === null || value === undefined) return null;
  if (field === 'count') {
    const str = typeof value === 'number' && Number.isSafeInteger(value) ? String(value) : value;
    if (typeof str === 'string' && /^(0|[1-9][0-9]{0,19})$/.test(str)) return str;
  } else if (field === 'flag') {
    if (value === true || value === 1) return true;
    if (value === false || value === 0) return false;
  } else if (field === 'bin') {
    if (typeof value === 'string' && /^\d{6}$/.test(value)) return value;
  } else if (typeof value === 'string' && value.length <= 96 && (value.match(/\d/g)?.length ?? 0) <= 6) {
    // No free text, URLs, email addresses or token-like punctuation.
    if (field === 'code' && /^[A-Za-z][A-Za-z0-9_ -]{0,95}$/.test(value)) return value;
    if (field === 'label' && /^[A-Za-z][A-Za-z0-9 .,&()'_-]{0,95}$/.test(value)) return value;
  }
  return null;
}
type Section = {
  source: string; status: 'OBSERVED' | 'EMPTY' | 'PARTIAL' | 'UNAVAILABLE';
  observedAt: string; responseDigest?: string; upstreamCorrelationId?: string; rows?: Obj[];
  reason?: string;
};
export function projectCardRegistryResponse(name: SourceName, value: unknown): Section {
  const observedAt = new Date().toISOString();
  const data = object(value);
  if (data.success === false || data.ok === false || data.isError === true || data.error ||
      !Array.isArray(data.rows) || !Number.isSafeInteger(data.rowCount) || data.rowCount !== data.rows.length ||
      typeof data.truncated !== 'boolean' || data.rows.length > MAX_ROWS + 1) throw new Error('INVALID_REGISTRY_RESPONSE');
  const fields: Record<string, Field> = sources[name].fields;
  const rows = data.rows.slice(0, MAX_ROWS).map(value => {
    const row = object(value);
    return Object.fromEntries(Object.entries(fields).map(([key, type]) => {
      if (!Object.prototype.hasOwnProperty.call(row, key)) throw new Error('REGISTRY_SCHEMA_MISMATCH');
      return [key, safeField(row[key],type)];
    }));
  });
  const status = data.truncated || data.rows.length > MAX_ROWS ? 'PARTIAL' : rows.length ? 'OBSERVED' : 'EMPTY';
  return {
    source: name, status, observedAt, rows,
    responseDigest: createHash('sha256').update(JSON.stringify(rows)).digest('hex'),
    ...(typeof data.correlationId === 'string' && /^[0-9a-f-]{36}$/i.test(data.correlationId) ? { upstreamCorrelationId: data.correlationId } : {}),
  };
}
type Query = (sql: string, params: string[], maxRows: number, correlationId: string) => Promise<unknown>;
export async function readCardRegistry(name: CardRegistryTool, correlationId: string, query: Query) {
  if (!Object.prototype.hasOwnProperty.call(domains,name)) throw new Error('UNKNOWN_CARD_REGISTRY_TOOL');
  const sections: Section[] = [];
  // Small fan-out. A failed source stays UNAVAILABLE and never becomes an empty registry.
  const requested = domains[name];
  for (let offset = 0; offset < requested.length; offset += 3) {
    const batch = requested.slice(offset,offset+3);
    const results = await Promise.allSettled(batch.map(async key => {
      const source = sources[key];
      return projectCardRegistryResponse(key, await query(source.sql, [...source.params], MAX_ROWS+1, correlationId));
    }));
    results.forEach((r,i) => sections.push(r.status === 'fulfilled' ? r.value :
      {source:batch[i],status:'UNAVAILABLE',observedAt:new Date().toISOString(),reason:'SOURCE_READ_OR_SCHEMA_FAILURE'}));
  }
  const get = (source: SourceName) => sections.find(s => s.source === source);
  const issuer = get('issuerRegistrations'), processor = get('processorRegistrations');
  const names = (s: Section) => [...new Set(s.rows?.map(r => typeof r.issuer === 'string' ? r.issuer.toLowerCase().trim() : null).filter(Boolean))].sort();
  const comparison = issuer?.status === 'OBSERVED' && processor?.status === 'OBSERVED' ?
      (names(issuer).length && names(processor).length ? JSON.stringify(names(issuer)) === JSON.stringify(names(processor)) ?
        'INTERNAL_NAMES_AGREE_NOT_ATTESTED' : 'CONFLICTING_INTERNAL_ISSUER_NAMES' : 'NOT_ASSESSED') : 'NOT_ASSESSED';
  return {
    programme: PROGRAM, correlationId, classification:'LOCAL_IMPLEMENTATION',
    source: 'Azure SQL KoreNetProd via mcp-sql (fixed parameterized reads)',
    observation: sections.some(s => s.status === 'UNAVAILABLE' || s.status === 'PARTIAL') ? 'PARTIAL_RECOVERY' : 'LOCAL_RECORDS_OBSERVED',
    sections, issuerComparison: comparison,
    credentialScope:'KOREONE entity metadata; BIN credential candidate matched by first six digits only, not an assignment',
    externalEvidence:{executedAgreements:'NOT_RETRIEVED',mastercardIca:'NOT_VERIFIED',cosmos:'UNAVAILABLE_NO_APPROVED_READ_BINDING',repositoryAttestation:'NOT_QUERIED_BY_THIS_TOOL'},
    institutionalAuthority:'UNVERIFIED', spendability:'NOT_ASSESSED', releaseDecision:'NOT_ASSESSED',
    note:'Internal REGISTERED, active flags, routing prefixes, credential counts, gate statuses or evidence digests do not establish issuer/sponsor/association authority, certification, funded balances or production permission. No writes performed.',
  };
}
