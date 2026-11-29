import test from 'node:test';
import assert from 'node:assert/strict';
import {statutoryEstimate} from './statutory.mjs';
const row=(period)=>({period,gross:'800000',uifRemuneration:'800000',sdlRemuneration:'800000',uifAlreadyRemitted:'0'});
const base={paymentPeriod:'2026-11',periods:[row('2026-02'),row('2026-03')],uifEligible:true,sdlLiable:true};
test('tax year boundary and capped estimates',()=>{const r=statutoryEstimate(base);assert.equal(r.priorTaxYearGross,'800000.00');assert.equal(r.currentTaxYearGross,'800000.00');assert.equal(r.employeeUifEstimate,'354.24');assert.equal(r.sdlEstimate,'16000.00');assert.equal(r.paye,null);assert.match(r.payeTreatment,/DIRECTIVE/);assert.equal(r.preloaded,false);});
test('exempt and previously remitted contributions',()=>{const r=statutoryEstimate({...base,periods:[{...row('2026-03'),uifAlreadyRemitted:'177.12'}],sdlLiable:false});assert.equal(r.employeeUifEstimate,'0.00');assert.equal(r.sdlEstimate,'0.00');});
test('reject invalid periods, duplicates and future accrual',()=>{for(const periods of [[row('2026-03'),row('2026-03')],[row('2026-12')],[row('2024-12')],[row('2026-13')]])assert.throws(()=>statutoryEstimate({...base,periods}));});
