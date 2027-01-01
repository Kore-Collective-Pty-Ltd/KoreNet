import test from "node:test";import assert from "node:assert/strict";
import {standards,capabilities,domains,validateSnapshot,domainObservations,editionOverlays,assuranceTargets,trainingTarget,resolveCombinedProfile,validateExecutionRead,resolveRolloutScope} from "../src/catalog.mjs";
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

import {readFileSync,existsSync} from "node:fs";
const descriptor=JSON.parse(readFileSync(new URL("../src/omega7777-profile.json",import.meta.url),"utf8"));
test("combined shorthand resolves base and expanded without authority",()=>{
 assert.equal(resolveCombinedProfile(descriptor,"omega7777").id,"OMEGA7777");
 assert.equal(resolveCombinedProfile(descriptor,"omega7777 and expanded only").id,"ACTIONS777");
 assert.equal(descriptor.expanded.inherits,descriptor.base.id);
 assert.deepEqual(descriptor.base.groups.map(g=>g.id),["SKILLS777","TIERS777"]);
 assert.deepEqual(descriptor.base.groups.flatMap(g=>g.members).sort(),descriptor.base.modifierGroups.flatMap(g=>g.members).sort());
 assert.equal(descriptor.base.inventoryPolicy.completeness,"ENUMERATION_REQUIRED");
 assert.equal(resolveCombinedProfile(descriptor,"Actions777").id,"ACTIONS777");
 assert.equal(resolveCombinedProfile(descriptor,"Skills777").id,"SKILLS777");
 assert.equal(resolveCombinedProfile(descriptor,"Tiers777").id,"TIERS777");
 for(const id of ["upstream","downstream","fibre"]) assert.ok(descriptor.expanded.targets.some(t=>t.id===id));
 for(const id of ["vip-portal","microsoft-365","customer-portal","tenant-portal"]) assert.ok(descriptor.base.portalSurfaces.some(t=>t.id===id));
 assert.ok(descriptor.expanded.targets.every(t=>t.state==="NOT_VERIFIED"));
 assert.throws(()=>resolveCombinedProfile(descriptor,"unknown"));
 assert.throws(()=>resolveCombinedProfile({...descriptor,policy:{...descriptor.policy,grantsAuthorization:true}},"omega7777"));
});
test("canonical descriptor snapshot cannot drift when estate branch is present",()=>{
 const canonical=new URL("../../../services/shared/omega7777_profiles.v1.json",import.meta.url);
 if(existsSync(canonical)) assert.deepEqual(descriptor,JSON.parse(readFileSync(canonical,"utf8")));
});

test("unavailable convergence never implies zero missing registrations",()=>{
 assert.equal(validateSnapshot({sections:[],convergence:null}).convergence,null);
 assert.equal(validateSnapshot({sections:[],convergence:null}).execution.operatorEntitlement,"NOT_VERIFIED");
});
test("execution evidence cannot grant browser execution",()=>{
 const e=validateExecutionRead(null);
 assert.equal(e.executionAttempted,false);
 assert.throws(()=>validateExecutionRead({...e,executionAttempted:true}));
 assert.throws(()=>validateExecutionRead({...e,operatorEntitlement:"VERIFIED"}));
 assert.equal(validateExecutionRead({...e,transportAndRegistry:"OBSERVED_READY",delegatedExecute:"OBSERVED"}).operatorEntitlement,"NOT_VERIFIED");
});
test("explicit scope selects item or all declared estate families",()=>{
 const item=descriptor.base.estateFamilies.find(x=>!descriptor.base.portalSurfaces.some(y=>y.id===x.id));
 assert.equal(resolveRolloutScope(descriptor,"Actions777",{kind:"ITEM",id:item.id}).targets.length,1);
 assert.equal(resolveRolloutScope(descriptor,"Actions777",{kind:"ESTATE"}).targets.length,descriptor.base.estateFamilies.length+descriptor.base.portalSurfaces.length);
 assert.throws(()=>resolveRolloutScope(descriptor,"Actions777",null));
 assert.throws(()=>resolveRolloutScope(descriptor,"Actions777",{kind:"ITEM",id:"unregistered"}));
});
