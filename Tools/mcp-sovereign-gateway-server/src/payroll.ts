/**
 * KoreNet Payroll — read-only payroll visibility ported in-gateway from
 * Tools/mcp-payroll-server (phase 1 #8707 + phase 2 statutory draft
 * reconciliation). Same contracts: aggregate-only CRM reads, unpersisted
 * gross previews, draft reconciliation over caller-supplied rows, and an
 * evidence-reference inventory. No employee identifiers, account numbers,
 * tax IDs or credentials are returned; nothing is persisted or dispatched.
 *
 * CRM_API_KEY contract per Scripts/crm_payroll_export.py — injected by an
 * approved secret mechanism (PAYROLL_CRM_API_KEY, falling back to
 * CRM_API_KEY). The service key is not an end-user authorization mechanism.
 */

import { createHash, randomUUID } from 'node:crypto';

const MAX_EMPLOYEES = 500;
const MAX_PAGES = 5;
const CRM_BASE = (process.env['PAYROLL_CRM_BASE_URL'] ?? 'https://crm.korenet.cloud').replace(/\/+$/, '');
const ROSTER_PATH = '/api/v1/payroll/roster/export';

export function payrollCrmConfigured(): boolean {
  return Boolean((process.env['PAYROLL_CRM_API_KEY'] ?? process.env['CRM_API_KEY'] ?? '').trim());
}

export type PayrollCrmReader = (path: string) => Promise<unknown>;

/** Route-allowlisted CRM reader — identical allowlist to mcp-payroll-server. */
export function createPayrollCrmReader(): PayrollCrmReader {
  const key = (process.env['PAYROLL_CRM_API_KEY'] ?? process.env['CRM_API_KEY'] ?? '').trim();
  if (!key) throw new Error('CRM_AUTH_REQUIRED');
  return async (path: string) => {
    const rosterOk = new RegExp(`^${ROSTER_PATH.replace(/\//g, '\\/')}\\?status=ACTIVE&limit=100&page=[1-${MAX_PAGES}]$`).test(path);
    const allowed = rosterOk || ['/api/payroll/config', '/api/payroll/benefits/summary'].includes(path);
    if (!allowed) throw new Error('ROUTE_NOT_ALLOWED');
    const r = await fetch(`${CRM_BASE}${path}`, {
      method: 'GET',
      redirect: 'error',
      signal: AbortSignal.timeout(30000),
      headers: {
        Accept: 'application/json',
        'X-KoreNet-Service-Key': key,
        'X-API-Key': key,
        'X-Correlation-Id': randomUUID(),
      },
    });
    if (!r.ok) throw new Error(`CRM_HTTP_${r.status}`);
    try {
      return await r.json();
    } catch {
      throw new Error('CRM_INVALID_JSON');
    }
  };
}

type CrmEmployee = Record<string, unknown>;
type CrmRosterPage = { total?: unknown; employees?: unknown };

/** Aggregate quality indicators over the complete active roster — no identifiers returned. */
export async function payrollRosterSummary(read: PayrollCrmReader): Promise<Record<string, unknown>> {
  let total: number | undefined;
  let count = 0, missingBank = 0, missingIdentity = 0, invalidCurrency = 0;
  const ids = new Set<string>();
  const currencies = new Map<string, number>();
  const addresses = new Map<string, number>();
  let omittedKoreId = 0, unusableKoreId = 0, missingAddress = 0;
  for (let page = 1; page <= MAX_PAGES; page++) {
    const data = (await read(`${ROSTER_PATH}?status=ACTIVE&limit=100&page=${page}`)) as CrmRosterPage;
    if (!data || !Number.isSafeInteger(data.total) || (data.total as number) < 0 || (data.total as number) > MAX_EMPLOYEES
        || !Array.isArray(data.employees) || data.employees.length > 100) throw new Error('ROSTER_SCHEMA_INVALID');
    if (total === undefined) total = data.total as number;
    if (total !== data.total) throw new Error('ROSTER_TOTAL_CHANGED');
    for (const raw of data.employees as CrmEmployee[]) {
      if (!raw || typeof raw !== 'object' || typeof raw['employee_id'] !== 'string' || !String(raw['employee_id']).trim()) throw new Error('EMPLOYEE_ID_MISSING');
      const id = String(raw['employee_id']).trim();
      if (ids.has(id)) throw new Error('DUPLICATE_EMPLOYEE_ID');
      ids.add(id); count++;
      const currency = typeof raw['currency'] === 'string' ? raw['currency'].trim().toUpperCase() : '';
      if (/^[A-Z]{3}$/.test(currency)) currencies.set(currency, (currencies.get(currency) ?? 0) + 1); else invalidCurrency++;
      const account = String(raw['account_number'] ?? '').trim();
      if (!account || /^(KORE-|SSI-|NOSTRO-|VAULT-)/i.test(account) || !String(raw['bank_name'] ?? '').trim()) missingBank++;
      // Report schema omissions separately from empty payroll fields. Never
      // derive a KoreID from another identifier or count a non-string as a link.
      const identity = raw['kore_id'];
      if (!Object.prototype.hasOwnProperty.call(raw, 'kore_id')) omittedKoreId++;
      else if (identity != null && typeof identity !== 'string') unusableKoreId++;
      if (typeof identity !== 'string' || !identity.trim()) missingIdentity++;
      const email = typeof raw['email'] === 'string' ? raw['email'].trim().toLowerCase() : '';
      if (!email) missingAddress++;
      else addresses.set(email, (addresses.get(email) ?? 0) + 1);
    }
    if (count > total) throw new Error('ROSTER_PAGINATION_MISMATCH');
    if (count === total) {
      const shared = [...addresses.values()].filter(n => n > 1);
      return {
        state: 'READ_ONLY_SNAPSHOT', activeCount: count,
        currencyCounts: Object.fromEntries(currencies),
        invalidCurrency, missingOrInternalBankDestination: missingBank, missingKoreId: missingIdentity,
        identityDiagnostics: {
          scope: 'ACTIVE_EXPORT_ONLY', omittedKoreIdField: omittedKoreId,
          invalidKoreIdType: unusableKoreId, missingOrOmittedEmail: missingAddress,
          sharedEmailGroups: shared.length, sharedEmailRows: shared.reduce((sum, n) => sum + n, 0),
          allocationMatch: 'NOT_VERIFIED',
        },
        bankOwnership: 'NOT_VERIFIED', fastPass: 'NOT_VERIFIED', eternalGateway: 'NOT_VERIFIED',
        treaties: 'NOT_VERIFIED', carb: 'NOT_VERIFIED', statutory: 'NOT_VERIFIED', preload: 'NOT_VERIFIED',
      };
    }
    if (!(data.employees as unknown[]).length) throw new Error('ROSTER_PAGINATION_MISMATCH');
  }
  throw new Error('ROSTER_PAGINATION_MISMATCH');
}

/** Locked payroll configuration + benefit scheme count — not enrollment proof. */
export async function payrollPolicySummary(read: PayrollCrmReader): Promise<Record<string, unknown>> {
  const config = (await read('/api/payroll/config')) as Record<string, unknown> | null;
  const benefits = (await read('/api/payroll/benefits/summary')) as { schemes?: unknown } | null;
  if (!config || typeof config['payroll_config_locked'] !== 'boolean' || !Array.isArray(benefits?.schemes)) throw new Error('CRM_POLICY_SCHEMA_INVALID');
  return {
    state: 'READ_ONLY_SNAPSHOT',
    payrollConfigLocked: config['payroll_config_locked'],
    benefitSchemeCount: benefits.schemes.length,
    employeeBenefitEnrollment: 'NOT_VERIFIED',
    crmSalaryBasis: 'NET_PAY_PER_SOURCE_POLICY',
    statutoryRemittance: 'NOT_VERIFIED',
  };
}

const DECIMAL = /^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/;

const money = (value: unknown): bigint => {
  if (typeof value !== 'string' || !DECIMAL.test(value)) throw new Error('INVALID_DECIMAL_AMOUNT');
  const [whole, fraction = ''] = value.split('.');
  return BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
};
const format = (cents: bigint): string => (cents / 100n).toString() + '.' + (cents % 100n).toString().padStart(2, '0');

/** Unpersisted gross arrears preview — never writes net pay or executes payroll. */
export function payrollGrossPreview(input: { monthlyGross: string; months: number; employeeCount: number; currency: string }): Record<string, unknown> {
  const gross = money(input.monthlyGross);
  const { months, employeeCount, currency } = input;
  if (gross <= 0n || !Number.isInteger(months) || months < 1 || months > 120
      || !Number.isInteger(employeeCount) || employeeCount < 1 || employeeCount > MAX_EMPLOYEES
      || typeof currency !== 'string' || !/^[A-Z]{3}$/.test(currency)) throw new Error('INVALID_PREVIEW_INPUT');
  const monthly = gross * BigInt(employeeCount);
  return {
    state: 'UNPERSISTED_GROSS_PREVIEW', currency, months, employeeCount,
    monthlyGrossPerEmployee: format(gross), monthlyGrossTotal: format(monthly),
    arrearsGrossTotal: format(monthly * BigInt(months)),
    netPay: null, paye: null, uif: null, sdl: null, benefits: null, carb: null,
    blockers: ['EMPLOYMENT_AND_PERIOD_VALIDATION', 'JURISDICTION_SPECIFIC_STATUTORY_CALCULATION', 'BENEFIT_AND_CARB_POLICY', 'GROSS_TO_NET_RECONCILIATION', 'AUTHORIZED_DRAFT_API_REQUIRED'],
    financialExecution: false, preloaded: false,
  };
}

const DRAFT_FIELDS = ['gross', 'paye', 'employeeUif', 'employerUif', 'sdl', 'employeeBenefits', 'employerBenefits'] as const;
const PERIOD_OK = /^20[0-9]{2}-(0[1-9]|1[0-2])$/;
const EVIDENCE_FIELDS = ['employment', 'bankOwnership', 'taxCalculation', 'benefits', 'carb', 'fastPass', 'eternalGateway', 'treatyEligibility', 'funding', 'approval'] as const;

export type PayrollDraftRow = {
  employeeRef: string;
  period: string;
  gross: string;
  paye: string;
  employeeUif: string;
  employerUif: string;
  sdl: string;
  employeeBenefits: string;
  employerBenefits: string;
  calculationRef?: string;
};

/** Reconcile supplied ZAR payroll amounts by employee/month. Does not calculate
 *  statutory rates, authenticate evidence or persist payroll. */
export function payrollReconcileStatutoryDraft(input: { employeeCount: number; periods: string[]; rows: PayrollDraftRow[] }): Record<string, unknown> {
  const { employeeCount, periods, rows } = input;
  if (!Number.isInteger(employeeCount) || employeeCount < 1 || employeeCount > MAX_EMPLOYEES
      || !Array.isArray(periods) || periods.length < 1 || periods.length > 120
      || periods.some(p => !PERIOD_OK.test(p)) || new Set(periods).size !== periods.length
      || !Array.isArray(rows) || rows.length > 60000) throw new Error('INVALID_DRAFT_SCOPE');
  const months = new Set(periods);
  const seen = new Set<string>();
  const people = new Set<string>();
  const totals: Record<string, bigint> = Object.fromEntries(DRAFT_FIELDS.map(f => [f, 0n]));
  let net = 0n, employer = 0n, missing = 0;
  const records: unknown[][] = [];
  for (const row of rows) {
    if (!row || typeof row.employeeRef !== 'string' || !/^EMP-[A-Z0-9-]{1,40}$/.test(row.employeeRef) || !months.has(row.period)) throw new Error('INVALID_ROW_SCOPE');
    const key = `${row.employeeRef}:${row.period}`;
    if (seen.has(key)) throw new Error('DUPLICATE_EMPLOYEE_PERIOD');
    seen.add(key); people.add(row.employeeRef);
    const v = Object.fromEntries(DRAFT_FIELDS.map(f => [f, money(row[f as keyof PayrollDraftRow])]));
    if ((v['gross'] as bigint) <= 0n) throw new Error('INVALID_GROSS');
    const n = (v['gross'] as bigint) - (v['paye'] as bigint) - (v['employeeUif'] as bigint) - (v['employeeBenefits'] as bigint);
    if (n < 0n) throw new Error('DEDUCTIONS_EXCEED_GROSS');
    const e = (v['gross'] as bigint) + (v['employerUif'] as bigint) + (v['sdl'] as bigint) + (v['employerBenefits'] as bigint);
    for (const f of DRAFT_FIELDS) totals[f] = (totals[f] as bigint) + (v[f] as bigint);
    net += n; employer += e;
    if (typeof row.calculationRef !== 'string' || !/^CALC-[A-Za-z0-9-]{1,80}$/.test(row.calculationRef)) missing++;
    records.push([key, ...DRAFT_FIELDS.map(f => format(v[f] as bigint)), row.calculationRef ?? null]);
  }
  if (people.size !== employeeCount || seen.size !== employeeCount * months.size) throw new Error('INCOMPLETE_EMPLOYEE_PERIOD_MATRIX');
  records.sort((a, b) => (a[0] as string) < (b[0] as string) ? -1 : (a[0] as string) > (b[0] as string) ? 1 : 0);
  const digest = createHash('sha256').update(JSON.stringify({ employeeCount, periods: [...months].sort(), records })).digest('hex');
  return {
    state: 'UNPERSISTED_RECONCILIATION', currency: 'ZAR', employeeCount, periodCount: months.size, rowCount: seen.size,
    totals: Object.fromEntries(DRAFT_FIELDS.map(f => [f, format(totals[f] as bigint)])),
    netPayTotal: format(net), employerCostTotal: format(employer),
    missingCalculationRefs: missing, calculationAuthority: 'NOT_VERIFIED', digest,
    preloaded: false, financialExecution: false,
  };
}

/** Inventory opaque evidence references. Supplied references are never verified. */
export function payrollEvidenceChecklist(input: { referenceIds: Record<string, string | undefined> }): Record<string, unknown> {
  const { referenceIds } = input;
  if (!referenceIds || typeof referenceIds !== 'object') throw new Error('INVALID_EVIDENCE_INPUT');
  return {
    state: 'REFERENCE_INVENTORY_ONLY',
    items: EVIDENCE_FIELDS.map(key => ({
      requirement: key,
      status: typeof referenceIds[key] === 'string' && /^REF-[A-Za-z0-9-]{1,100}$/.test(referenceIds[key] as string) ? 'REFERENCE_SUPPLIED_NOT_VERIFIED' : 'MISSING',
    })),
    releaseDecision: 'NO_GO', preloaded: false, financialExecution: false,
  };
}
