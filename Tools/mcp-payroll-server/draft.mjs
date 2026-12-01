import {createHash} from 'node:crypto';
const fields=['gross','paye','employeeUif','employerUif','sdl','employeeBenefits','employerBenefits'];
const amount=v=>{
 if(typeof v!=='string'||!/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/.test(v))throw Error('INVALID_AMOUNT');
 const [w,f='']=v.split('.');return BigInt(w)*100n+BigInt(f.padEnd(2,'0'));
};
const fmt=v=>(v/100n).toString()+'.'+(v%100n).toString().padStart(2,'0');
const periodOk=p=>typeof p==='string'&&/^20[0-9]{2}-(0[1-9]|1[0-2])$/.test(p);
const evidenceFields=['employment','bankOwnership','taxCalculation','benefits','carb','fastPass','eternalGateway','treatyEligibility','funding','approval'];
export function reconcileDraft({employeeCount,periods,rows}){
 if(!Number.isInteger(employeeCount)||employeeCount<1||employeeCount>500||!Array.isArray(periods)||periods.length<1||periods.length>120||periods.some(p=>!periodOk(p))||new Set(periods).size!==periods.length||!Array.isArray(rows)||rows.length>60000)throw Error('INVALID_DRAFT_SCOPE');
 const months=new Set(periods),seen=new Set(),people=new Set(),totals=Object.fromEntries(fields.map(f=>[f,0n]));
 let net=0n,employer=0n,missing=0;const records=[];
 for(const row of rows){
  if(!row||typeof row.employeeRef!=='string'||!/^EMP-[A-Z0-9-]{1,40}$/.test(row.employeeRef)||!months.has(row.period))throw Error('INVALID_ROW_SCOPE');
  const key=row.employeeRef+':'+row.period;if(seen.has(key))throw Error('DUPLICATE_EMPLOYEE_PERIOD');
  seen.add(key);people.add(row.employeeRef);
  const v=Object.fromEntries(fields.map(f=>[f,amount(row[f])]));
  if(v.gross<=0n)throw Error('INVALID_GROSS');
  const n=v.gross-v.paye-v.employeeUif-v.employeeBenefits;
  if(n<0n)throw Error('DEDUCTIONS_EXCEED_GROSS');
  const e=v.gross+v.employerUif+v.sdl+v.employerBenefits;
  for(const f of fields)totals[f]+=v[f];
  net+=n;employer+=e;
  if(typeof row.calculationRef!=='string'||!/^CALC-[A-Za-z0-9-]{1,80}$/.test(row.calculationRef))missing++;
  records.push([key,...fields.map(f=>fmt(v[f])),row.calculationRef??null]);
 }
 if(people.size!==employeeCount||seen.size!==employeeCount*months.size)throw Error('INCOMPLETE_EMPLOYEE_PERIOD_MATRIX');
 records.sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0);
 const digest=createHash('sha256').update(JSON.stringify({employeeCount,periods:[...months].sort(),records})).digest('hex');
 return {state:'UNPERSISTED_RECONCILIATION',currency:'ZAR',employeeCount,periodCount:months.size,rowCount:seen.size,totals:Object.fromEntries(fields.map(f=>[f,fmt(totals[f])])),netPayTotal:fmt(net),employerCostTotal:fmt(employer),missingCalculationRefs:missing,calculationAuthority:'NOT_VERIFIED',digest,preloaded:false,financialExecution:false};
}
export function evidenceChecklist({referenceIds}){
 if(!referenceIds||typeof referenceIds!=='object')throw Error('INVALID_EVIDENCE_INPUT');
 return {state:'REFERENCE_INVENTORY_ONLY',items:evidenceFields.map(key=>({requirement:key,status:typeof referenceIds[key]==='string'&&/^REF-[A-Za-z0-9-]{1,100}$/.test(referenceIds[key])?'REFERENCE_SUPPLIED_NOT_VERIFIED':'MISSING'})),releaseDecision:'NO_GO',preloaded:false,financialExecution:false};
}
