// Source: SARS 2027 employers guide, UIF and 2026/27 budget FAQ.
const rules={2026:{uifCap:1771200n,rate:1n},2027:{uifCap:1771200n,rate:1n}};
function cents(s){if(typeof s!=='string'||!/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/.test(s))throw Error('INVALID_AMOUNT');const [w,f='']=s.split('.');return BigInt(w)*100n+BigInt(f.padEnd(2,'0'));}
const fmt=v=>(v/100n).toString()+'.'+(v%100n).toString().padStart(2,'0');
function year(p){if(typeof p!=='string'||!/^20[0-9]{2}-(0[1-9]|1[0-2])$/.test(p))throw Error('INVALID_PERIOD');const [y,m]=p.split('-').map(Number);return y+(m>=3?1:0);}
const pct=v=>(v+50n)/100n;
export function statutoryEstimate({paymentPeriod,periods,uifEligible,sdlLiable}){
 const paymentYear=year(paymentPeriod);
 if(!rules[paymentYear]||typeof uifEligible!=='boolean'||typeof sdlLiable!=='boolean'||!Array.isArray(periods)||periods.length<1||periods.length>120)throw Error('UNSUPPORTED_STATUTORY_SCOPE');
 let gross=0n,uif=0n,sdl=0n,prior=0n,current=0n;const seen=new Set();
 for(const row of periods){
  if(!row||seen.has(row.period)||row.period>paymentPeriod)throw Error('INVALID_OR_DUPLICATE_ACCRUAL_PERIOD');
  const taxYear=year(row.period),rule=rules[taxYear];if(!rule)throw Error('UNSUPPORTED_TAX_YEAR');seen.add(row.period);
  const g=cents(row.gross),ub=cents(row.uifRemuneration),sb=cents(row.sdlRemuneration);
  const existing=cents(row.uifAlreadyRemitted);
  if(g<=0n||ub>g||sb>g||existing>pct(rule.uifCap))throw Error('INVALID_STATUTORY_BASE');
  gross+=g; if(taxYear<paymentYear)prior+=g;else current+=g;
  // This is a period-level funding estimate, not a remittance determination.
  const contribution=pct(ub<rule.uifCap?ub:rule.uifCap);
  if(uifEligible)uif+=contribution>existing?contribution-existing:0n;
  if(sdlLiable)sdl+=pct(sb);
 }
 return {state:'ESTIMATE_ONLY',currency:'ZAR',gross:fmt(gross),currentTaxYearGross:fmt(current),priorTaxYearGross:fmt(prior),employeeUifEstimate:fmt(uif),employerUifEstimate:fmt(uif),sdlEstimate:fmt(sdl),paye:null,netPay:null,payeTreatment:prior>0n?'PRIOR_YEAR_SARS_DIRECTIVE_AND_CURRENT_YEAR_CALCULATION_REVIEW':'CURRENT_YEAR_REMUNERATION_AGGREGATION_REQUIRED',blockers:['VALIDATE_EMPLOYEE_ELIGIBILITY_AND_CONTRIBUTION_HISTORY','VALIDATE_UIF_SDL_LIABILITY_AND_REMITTANCE_PERIODS','AUTHORITATIVE_PAYE_CALCULATION','EMPLOYER_APPROVAL'],financialExecution:false,preloaded:false};
}
