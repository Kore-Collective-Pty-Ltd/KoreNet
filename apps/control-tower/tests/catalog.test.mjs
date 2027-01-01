import test from "node:test";import assert from "node:assert/strict";
import {standards,capabilities,domains,validateSnapshot,domainObservations,editionOverlays,assuranceTargets,trainingTarget} from "../src/catalog.mjs";
test("all user-specified editions and modes are represented",()=>{
 assert.deepEqual(standards.map(x=>x.id),["OMEGA111","OMEGA777","PRIMEVAL","OMEGA_SUPREME","OMNIFINAL"]);
 assert.equal(capabilities.length,8);assert.equal(new Set(domains.map(x=>x.id)).size,domains.length);
});
test("unavailable or invalid sources never become verified",()=>{
 assert.throws(()=>validateSnapshot({sections:[]}));
 assert.throws(()=>validateSnapshot({sections:[{name:"ledger.finality",status:"PASS"}],convergence:{missing:[]}}));
 assert.throws(()=>validateSnapshot({sections:[{name:"a",status:"ERROR"},{name:"a",status:"ERROR"}],convergence:{missing:[]}}));
 const view=validateSnapshot({sections:[{name:"ledger.finality",status:"UNAVAILABLE"}],convergence:{missing:["sql"]}});
 assert.deepEqual(domainObservations(domains.find(x=>x.id==="omnifinal"),view).map(x=>x.status),["UNAVAILABLE","NOT_VERIFIED","NOT_VERIFIED"]);
});

test("estate overlays and assurance remain targets",()=>{assert.equal(editionOverlays.length,2);assert.equal(assuranceTargets.length,6);assert.equal(trainingTarget.status,"GATED_LIVE_NOT_SUBMITTED")});
