import {createHash} from 'node:crypto';
const idPattern=/^EMP-[A-Z0-9-]{1,40}$/;
const gateways=['fastpass','eternal-gateway','sovereign-gateway'];
const status=value=>typeof value==='string'?value.trim().toUpperCase():typeof value?.status==='string'?value.status.trim().toUpperCase():'';
const registered=value=>['REGISTERED','ACTIVE','ENROLLED'].includes(status(value));
const ref=value=>typeof value==='string'&&value.trim().length>0;
const cleanId=value=>typeof value==='string'&&idPattern.test(value);
const empty=()=>({reportedRegistered:0,reportedNotRegistered:0,unknown:0});
function classify(counter,value){
 if(registered(value))counter.reportedRegistered++;
 else if(['PENDING','REJECTED','REVOKED','EXPIRED','NOT_REGISTERED','INACTIVE','FAILED','SUSPENDED'].includes(status(value)))counter.reportedNotRegistered++;
 else counter.unknown++;
}
export async function onboardingSnapshot(read,{expectedEmployeeRefs=[]}={}){
 if(!Array.isArray(expectedEmployeeRefs)||expectedEmployeeRefs.length>500||expectedEmployeeRefs.some(x=>!cleanId(x))||new Set(expectedEmployeeRefs).size!==expectedEmployeeRefs.length)throw Error('INVALID_EXPECTED_EMPLOYEES');
 const seen=new Set(),counts=Object.fromEntries(gateways.map(g=>[g,empty()]));
 let total,missingKoreId=0,missingBank=0;
 for(let page=1;page<=5;page++){
  const data=await read('/api/v1/payroll/roster/export?status=ACTIVE&limit=100&page='+page);
  if(!data||!Number.isSafeInteger(data.total)||data.total<0||data.total>500||!Array.isArray(data.employees)||data.employees.length>100)throw Error('ROSTER_SCHEMA_INVALID');
  if(total===undefined)total=data.total;
  if(total!==data.total)throw Error('ROSTER_TOTAL_CHANGED');
  for(const row of data.employees){
   if(!row||!cleanId(row.employee_id))throw Error('EMPLOYEE_ID_INVALID');
   if(seen.has(row.employee_id))throw Error('DUPLICATE_EMPLOYEE_ID');
   seen.add(row.employee_id);
   if(!ref(row.kore_id))missingKoreId++;
   if(!ref(row.account_number)||/^(KORE-|SSI-|NOSTRO-|VAULT-)/i.test(row.account_number.trim())||!ref(row.bank_name))missingBank++;
   const regs=row.treatyRegistrations??row.treaty_registrations;
   for(const g of gateways)classify(counts[g],regs&&typeof regs==='object'?regs[g]:undefined);
  }
  if(seen.size>total)throw Error('ROSTER_PAGINATION_MISMATCH');
  if(seen.size===total){
   const matched=expectedEmployeeRefs.filter(x=>seen.has(x)).length;
   return {state:'CRM_REPORTED_ONLY',activeCount:total,expectedCount:expectedEmployeeRefs.length,matchedActiveCount:matched,notFoundInActiveRosterCount:expectedEmployeeRefs.length-matched,missingKoreId,missingOrInternalBankDestination:missingBank,gatewayRegistrationReports:counts,bankOwnership:'NOT_VERIFIED',externalTreatyEligibility:'NOT_VERIFIED',benefits:'NOT_VERIFIED',carb:'NOT_VERIFIED',preloaded:false,financialExecution:false};
  }
  if(!data.employees.length)throw Error('ROSTER_PAGINATION_MISMATCH');
 }
 throw Error('ROSTER_PAGINATION_MISMATCH');
}
export function planIntake({employeeRefs,periods,monthlyGross,currency}){
 if(!Array.isArray(employeeRefs)||!employeeRefs.length||employeeRefs.length>500||employeeRefs.some(x=>!cleanId(x))||new Set(employeeRefs).size!==employeeRefs.length)throw Error('INVALID_EMPLOYEE_REFS');
 if(!Array.isArray(periods)||!periods.length||periods.length>120||periods.some(x=>typeof x!=='string'||!/^20[0-9]{2}-(0[1-9]|1[0-2])$/.test(x))||new Set(periods).size!==periods.length)throw Error('INVALID_PERIODS');
 if(currency!=='ZAR'||typeof monthlyGross!=='string'||!/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/.test(monthlyGross))throw Error('INVALID_GROSS');
 const [w,f='']=monthlyGross.split('.');const cents=BigInt(w)*100n+BigInt(f.padEnd(2,'0'));if(cents<=0n)throw Error('INVALID_GROSS');
 const fmt=v=>(v/100n).toString()+'.'+(v%100n).toString().padStart(2,'0');
 const normalized={version:1,employeeRefs:[...employeeRefs].sort(),periods:[...periods].sort(),monthlyGross:fmt(cents),currency};
 const digest=createHash('sha256').update(JSON.stringify(normalized)).digest('hex');
 return {state:'UNPERSISTED_HR_INTAKE_PLAN',digest,employeeCount:employeeRefs.length,periodCount:periods.length,monthlyGrossPerEmployee:fmt(cents),totalGross:fmt(cents*BigInt(employeeRefs.length)*BigInt(periods.length)),currency,requiredSteps:['VERIFY_EMPLOYMENT','RECONCILE_ACTIVE_AND_INACTIVE_ROSTER','VERIFY_BANK_OWNERSHIP','COMPUTE_EFFECTIVE_DATED_STATUTORY_AMOUNTS','VERIFY_CARB_AND_BENEFIT_POLICY','VERIFY_GATEWAY_AND_TREATY_ELIGIBILITY','APPROVE_NON_DISBURSING_CRM_DRAFT'],crmUpdated:false,preloaded:false,financialExecution:false};
}
