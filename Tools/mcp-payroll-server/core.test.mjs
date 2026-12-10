import test from 'node:test';
import assert from 'node:assert/strict';
import { createCrmReader, rosterSummary, policySummary, previewGross } from './core.mjs';
const row=(id)=>({employee_id:id,full_name:'SYNTHETIC PRIVATE',account_number:'123456789',bank_name:'test',currency:'ZAR',kore_id:'synthetic'});
test('gross arrears exact and no execution',()=>{
 const r=previewGross({monthlyGross:'800000',months:12,employeeCount:2,currency:'ZAR'});
 assert.equal(r.arrearsGrossTotal,'19200000.00');assert.equal(r.netPay,null);assert.equal(r.preloaded,false);
});
test('reject invalid gross and counts',()=>{for(const monthlyGross of ['-1','1e6','1.001','0'])assert.throws(()=>previewGross({monthlyGross,months:12,employeeCount:2,currency:'ZAR'}));assert.throws(()=>previewGross({monthlyGross:'1',months:0,employeeCount:1,currency:'ZAR'}));});
test('aggregate only',async()=>{const r=await rosterSummary(async()=>({total:2,employees:[row('EMP-A'),row('EMP-B')]}));assert.equal(r.activeCount,2);assert.equal(r.fastPass,'NOT_VERIFIED');assert.doesNotMatch(JSON.stringify(r),/SYNTHETIC PRIVATE|123456789|EMP-A/);});
test('duplicate across pages fails closed',async()=>{let calls=0;await assert.rejects(rosterSummary(async()=>({total:2,employees:[row('same')]})),/DUPLICATE/);});
test('changed total and incomplete page fail closed',async()=>{let n=0;await assert.rejects(rosterSummary(async()=>++n===1?{total:3,employees:[row('a')]}:{total:2,employees:[row('b')]}),/TOTAL_CHANGED/);await assert.rejects(rosterSummary(async()=>({total:1,employees:[]})),/PAGINATION/);});
test('missing auth fails and no writes or redirects',async()=>{assert.throws(()=>createCrmReader(),/AUTH_REQUIRED/);const read=createCrmReader({key:'synthetic',fetchImpl:async(url,opts)=>{assert.equal(opts.method,'GET');assert.equal(opts.redirect,'error');assert.ok(url.startsWith('https://crm.korenet.cloud/'));return {ok:false,status:401};}});await assert.rejects(read('/api/payroll/run'),/ROUTE_NOT_ALLOWED/);await assert.rejects(read('/api/payroll/config'),/CRM_HTTP_401/);});
test('benefit summary avoids raw scheme data',async()=>{const r=await policySummary(async p=>p.endsWith('config')?{payroll_config_locked:true,secret:'private'}:{schemes:[{name:'private'}]});assert.equal(r.benefitSchemeCount,1);assert.doesNotMatch(JSON.stringify(r),/private/);});
