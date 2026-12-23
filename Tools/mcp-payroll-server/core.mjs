import { randomUUID } from 'node:crypto';

const MAX = 500;
const CRM = 'https://crm.korenet.cloud';
const rosterPath = '/api/v1/payroll/roster/export';

export function createCrmReader({ key, tokenProvider, fetchImpl = fetch } = {}) {
  if (typeof key !== 'string' || !key.trim()) throw Error('CRM_AUTH_REQUIRED');
  return async (path) => {
    if (!/^\/api\/v1\/payroll\/roster\/export\?status=ACTIVE&limit=100&page=[1-5]$/.test(path)
        && !['/api/payroll/config','/api/payroll/benefits/summary'].includes(path)) throw Error('ROUTE_NOT_ALLOWED');
    const headers = {Accept:'application/json','X-KoreNet-Service-Key':key,'X-API-Key':key,'X-Correlation-Id':randomUUID()};
    // Entra delegated bearer (connected M365 login) — sent alongside the
    // service key so the CRM can enforce per-user access level when present.
    if (tokenProvider) {
      const token = await tokenProvider();
      if (token) headers.Authorization = `Bearer ${token}`;
    }
    const r = await fetchImpl(CRM + path, {
      method:'GET', redirect:'error', signal:AbortSignal.timeout(30000),
      headers
    });
    if (!r.ok) throw Error('CRM_HTTP_' + r.status);
    try { return await r.json(); } catch { throw Error('CRM_INVALID_JSON'); }
  };
}

export async function rosterSummary(read) {
  let total, count=0, missingBank=0, missingIdentity=0, invalidCurrency=0;
  const ids = new Set(), currencies = new Map();
  for(let page=1; page<=5; page++){
    const data = await read(rosterPath+'?status=ACTIVE&limit=100&page='+page);
    if (!data || !Number.isSafeInteger(data.total) || data.total<0 || data.total>MAX || !Array.isArray(data.employees) || data.employees.length>100) throw Error('ROSTER_SCHEMA_INVALID');
    if(total===undefined) total=data.total;
    if(total!==data.total) throw Error('ROSTER_TOTAL_CHANGED');
    for(const row of data.employees){
      if(!row || typeof row!=='object' || typeof row.employee_id!=='string' || !row.employee_id.trim()) throw Error('EMPLOYEE_ID_MISSING');
      const id=row.employee_id.trim();
      if(ids.has(id)) throw Error('DUPLICATE_EMPLOYEE_ID');
      ids.add(id);count++;
      const currency=typeof row.currency==='string'?row.currency.trim().toUpperCase():'';
      if(/^[A-Z]{3}$/.test(currency)) currencies.set(currency,(currencies.get(currency)||0)+1);else invalidCurrency++;
      if(!String(row.account_number??'').trim() || /^(KORE-|SSI-|NOSTRO-|VAULT-)/i.test(String(row.account_number??'').trim()) || !String(row.bank_name??'').trim()) missingBank++;
      if(!String(row.kore_id??'').trim()) missingIdentity++;
    }
    if(count>total) throw Error('ROSTER_PAGINATION_MISMATCH');
    if(count===total) return {state:'READ_ONLY_SNAPSHOT',activeCount:count,currencyCounts:Object.fromEntries(currencies),invalidCurrency,missingOrInternalBankDestination:missingBank,missingKoreId:missingIdentity,bankOwnership:'NOT_VERIFIED',fastPass:'NOT_VERIFIED',eternalGateway:'NOT_VERIFIED',treaties:'NOT_VERIFIED',carb:'NOT_VERIFIED',statutory:'NOT_VERIFIED',preload:'NOT_VERIFIED'};
    if(!data.employees.length) throw Error('ROSTER_PAGINATION_MISMATCH');
  }
  throw Error('ROSTER_PAGINATION_MISMATCH');
}

export async function policySummary(read){
  const config=await read('/api/payroll/config');
  const benefits=await read('/api/payroll/benefits/summary');
  if(!config || typeof config.payroll_config_locked!=='boolean' || !Array.isArray(benefits?.schemes)) throw Error('CRM_POLICY_SCHEMA_INVALID');
  return {state:'READ_ONLY_SNAPSHOT',payrollConfigLocked:config.payroll_config_locked,benefitSchemeCount:benefits.schemes.length,employeeBenefitEnrollment:'NOT_VERIFIED',crmSalaryBasis:'NET_PAY_PER_SOURCE_POLICY',statutoryRemittance:'NOT_VERIFIED'};
}

const money = (value) => {
  if(typeof value!=='string' || !/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/.test(value)) throw Error('INVALID_DECIMAL_AMOUNT');
  const [whole,fraction='']=value.split('.');
  return BigInt(whole)*100n+BigInt(fraction.padEnd(2,'0'));
};
const format = (cents) => (cents/100n).toString()+'.'+(cents%100n).toString().padStart(2,'0');

export function previewGross({ monthlyGross, months, employeeCount, currency }){
  const gross=money(monthlyGross);
  if(gross<=0n || !Number.isInteger(months) || months<1 || months>120 || !Number.isInteger(employeeCount) || employeeCount<1 || employeeCount>MAX || typeof currency!=='string' || !/^[A-Z]{3}$/.test(currency)) throw Error('INVALID_PREVIEW_INPUT');
  const monthly=gross*BigInt(employeeCount);
  return {state:'UNPERSISTED_GROSS_PREVIEW',currency,months,employeeCount,monthlyGrossPerEmployee:format(gross),monthlyGrossTotal:format(monthly),arrearsGrossTotal:format(monthly*BigInt(months)),netPay:null,paye:null,uif:null,sdl:null,benefits:null,carb:null,blockers:['EMPLOYMENT_AND_PERIOD_VALIDATION','JURISDICTION_SPECIFIC_STATUTORY_CALCULATION','BENEFIT_AND_CARB_POLICY','GROSS_TO_NET_RECONCILIATION','AUTHORIZED_DRAFT_API_REQUIRED'],financialExecution:false,preloaded:false};
}
