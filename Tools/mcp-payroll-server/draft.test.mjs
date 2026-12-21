import test from 'node:test';
import assert from 'node:assert/strict';
import {reconcileDraft,evidenceChecklist} from './draft.mjs';
const row=(employeeRef='EMP-A',period='2026-01')=>({employeeRef,period,gross:'800000',paye:'100000',employeeUif:'100',employerUif:'100',sdl:'8000',employeeBenefits:'5000',employerBenefits:'6000',calculationRef:'CALC-SYNTHETIC'});
test('exact accounting reconciliation only',()=>{const r=reconcileDraft({employeeCount:1,periods:['2026-01'],rows:[row()]});assert.equal(r.netPayTotal,'694900.00');assert.equal(r.employerCostTotal,'814100.00');assert.equal(r.calculationAuthority,'NOT_VERIFIED');assert.equal(r.preloaded,false);assert.doesNotMatch(JSON.stringify(r),/EMP-A|CALC-SYNTHETIC/);});
test('duplicate and incomplete matrix rejected',()=>{assert.throws(()=>reconcileDraft({employeeCount:1,periods:['2026-01'],rows:[row(),row()]}),/DUPLICATE/);assert.throws(()=>reconcileDraft({employeeCount:1,periods:['2026-01','2026-02'],rows:[row()]}),/INCOMPLETE/);});
test('overdeduction and invalid decimal rejected',()=>{for(const paye of ['800001','1.001','-1'])assert.throws(()=>reconcileDraft({employeeCount:1,periods:['2026-01'],rows:[{...row(),paye}]}));});
test('digest independent of input order',()=>{const rows=[row('EMP-A'),row('EMP-B')];const a={employeeCount:2,periods:['2026-01'],rows};assert.equal(reconcileDraft(a).digest,reconcileDraft({...a,rows:[...rows].reverse()}).digest);});
test('reference is not proof or approval',()=>{const r=evidenceChecklist({referenceIds:{approval:'REF-123',fastPass:'REF-456'}});assert.equal(r.releaseDecision,'NO_GO');assert.equal(r.items.find(x=>x.requirement==='approval').status,'REFERENCE_SUPPLIED_NOT_VERIFIED');assert.equal(r.items.find(x=>x.requirement==='carb').status,'MISSING');});
