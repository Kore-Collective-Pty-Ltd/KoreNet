// Design catalogue: names describe intended scope, not independently certified authority.
export const standards = Object.freeze([
 {id:"OMEGA111",name:"Omega111",edition:"Apex Elite Supreme Totality",scope:"Executive oversight and estate-wide governance"},
 {id:"OMEGA777",name:"Omega777",edition:"Full Master Sovereign",scope:"Governed operations and sovereign-system coordination"},
 {id:"PRIMEVAL",name:"Primeval",edition:"Grandmaster",scope:"Expert orchestration and architecture"},
 {id:"OMEGA_SUPREME",name:"Omega Supreme",edition:"Quantum Nexus Totality",scope:"Unified intelligence, dependencies and simulation"},
 {id:"OMNIFINAL",name:"OmniFinal",edition:"Finality & Evidence Assurance",scope:"Reconciliation and independently verifiable completion"}
]);
export const capabilities = Object.freeze([
 {id:"ONEKORE",name:"OneKore",scope:"Estate-wide integration"},
 {id:"KOREONE",name:"KoreOne",scope:"Unified identity and account context"},
 {id:"PASSPORT",name:"Passport",scope:"Internal credentials and delegated roles; no legal travel status implied"},
 {id:"SYMBOLIC",name:"Symbolic",scope:"Semantic reasoning and orchestration"},
 {id:"UNIVERSAL",name:"Universal",scope:"Cross-service coordination"},
 {id:"OMNIVERSAL",name:"Omniversal",scope:"Multi-domain scenario and dependency modeling"},
 {id:"WORLD_EXPERT",name:"World Expert",scope:"Specialist knowledge and decision support"},
 {id:"ADVANCED_ENTERPRISE",name:"Advanced Enterprise",scope:"Corporate operations and governance"}
]);
export const domains = Object.freeze([
 {id:"apex",name:"Apex Command",scope:"Executive oversight and strategic objectives",sources:["gateways.convergence"]},
 {id:"campaigns",name:"Campaign Command",scope:"Campaign objectives, milestones and orchestration",sources:[]},
 {id:"missions",name:"Mission Command",scope:"Mission lifecycle and governed recovery",sources:[]},
 {id:"essl",name:"ESSL",scope:"Scenario modeling, assumptions, risks and simulation evidence",sources:[]},
 {id:"alie",name:"ALIE",scope:"Liquidity intelligence and forecasting",sources:["liquidity.status","vaults.status"]},
 {id:"rce",name:"Reality Creation Engine",scope:"Hypotheses, interventions and measurable outcomes",sources:[]},
 {id:"quantum",name:"Quantum Nexus",scope:"Dependency mapping and intelligence consolidation",sources:["gateways.convergence"]},
 {id:"fleet",name:"Fleet Command",scope:"Agent coordination and durable acknowledgements",sources:[]},
 {id:"onekore",name:"OneKore",scope:"Estate-wide integration and service discovery",sources:["gateways.convergence"]},
 {id:"koreone",name:"KoreOne Passport",scope:"Internal identity, credentials and delegated authority",sources:[]},
 {id:"symbolic",name:"Symbolic Intelligence",scope:"Semantic reasoning and orchestration",sources:[]},
 {id:"expert",name:"World Expert",scope:"Specialist decision support",sources:[]},
 {id:"enterprise",name:"Enterprise Command",scope:"Operations and corporate governance",sources:["cards.health","bonds.health"]},
 {id:"sovereign",name:"Sovereign Command",scope:"Institutional coordination and operational visibility",sources:["bank.management_status","nodedesk.management","payments.metrics"]},
 {id:"evidence",name:"Evidence & Approvals",scope:"Signed decisions and audit receipts",sources:[]},
 {id:"omnifinal",name:"OmniFinal",scope:"Finality, reconciliation and evidence of completion",sources:["ledger.finality","atomic.metrics","bridges.health"]},
 {id:"warroom",name:"War Room",scope:"Incident triage and remediation status",sources:["gateways.convergence","crypto.health"]}
]);
export function validateSnapshot(value){
 if(!value || !Array.isArray(value.sections) || !value.convergence || !Array.isArray(value.convergence.missing)) throw new Error("Invalid or incomplete snapshot contract");
 const ids=new Set();
 const sections=value.sections.map(s=>{
   if(!s || typeof s.name!=="string" || !s.name.trim() || ids.has(s.name) || !["RESPONSE_RECEIVED","UNAVAILABLE","ERROR"].includes(s.status)) throw new Error("Invalid source observation");
   ids.add(s.name);
   return {name:s.name,status:s.status};
 });
 if(value.convergence.missing.some(x=>typeof x!=="string" || !x.trim())) throw new Error("Invalid missing registration entry");
 return {sections, convergence:{missing:[...new Set(value.convergence.missing)]}};
}
export function domainObservations(domain, snapshot){
 return domain.sources.map(name=>snapshot?.sections.find(s=>s.name===name) ?? {name,status:"NOT_VERIFIED"});
}

export const editionOverlays = Object.freeze(["Infinity Prime+++","Eternal Supreme Celestial Quantum Transcendental"]);
export const assuranceTargets = Object.freeze(["GAPA","KIP","PCI DSS","ISO 27001","MQSGA","Full Sovereign Certified"]);
export const trainingTarget = Object.freeze({target:"GT-0",status:"GATED_LIVE_NOT_SUBMITTED"});

// Combined profile lookups are descriptive, never an execution or certification grant.
export function resolveCombinedProfile(descriptor, identifier) {
  if (descriptor?.schema !== "korenet.omega7777-combined-profiles/v1" ||
      descriptor.base?.id !== "OMEGA7777" || descriptor.expanded?.id !== "OMEGA7777-EXPANDED" ||
      descriptor.expanded?.inherits !== descriptor.base.id ||
      ["grantsAuthorization","certifies","executesFinancialOperations","startsGT0","claimsLegalSovereignty","claimsDeployment"].some(k=>descriptor.policy?.[k] !== false)) {
    throw new Error("Invalid combined profile");
  }
  if (typeof identifier !== "string") throw new Error("Unknown combined profile identifier");
  const normalized=identifier.trim().toLowerCase();
  for(const entry of [descriptor.base,descriptor.expanded]){
    if([entry.id,entry.displayName,...entry.aliases].some(alias=>alias.toLowerCase()===normalized)) return entry;
  }
  throw new Error("Unknown combined profile identifier");
}
