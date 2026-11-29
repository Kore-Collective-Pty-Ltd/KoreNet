import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';
import { createCrmReader, rosterSummary, policySummary, previewGross } from './core.mjs';

import {reconcileDraft,evidenceChecklist} from './draft.mjs';

import {onboardingSnapshot,planIntake} from './onboarding.mjs';
import {statutoryEstimate} from './statutory.mjs';
const server = new McpServer({name:'korenet-payroll-mcp',version:'0.1.0'});
const call = (fn) => async (input) => {
  try {
    const data = await fn(input);
    return {content:[{type:'text',text:JSON.stringify(data)}]};
  } catch (err) {
    const reason = err instanceof Error && /^[A-Z][A-Z0-9_]{1,80}$/.test(err.message) ? err.message : 'UPSTREAM_OR_VALIDATION_FAILURE';
    return {isError:true,content:[{type:'text',text:JSON.stringify({state:'BLOCKED',reason})}]};
  }
};
const read = () => createCrmReader({key:process.env.CRM_API_KEY});
server.tool('payroll_roster_summary','Read the complete active CRM roster and return aggregate quality indicators only. No employee identifiers or banking details returned.',{},call(()=>rosterSummary(read())));
server.tool('payroll_policy_summary','Read locked payroll configuration and benefits scheme count; not proof of employee registration or remittance.',{},call(()=>policySummary(read())));
server.tool('payroll_gross_preview','Calculate an unpersisted gross arrears preview; never writes net pay or executes payroll.',{monthlyGross:z.string(),months:z.number().int().min(1).max(120),employeeCount:z.number().int().min(1).max(500),currency:z.string().regex(/^[A-Z]{3}$/)},call(previewGross));
const decimal=z.string().regex(/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/);
const payrollRow=z.object({employeeRef:z.string().regex(/^EMP-[A-Z0-9-]{1,40}$/),period:z.string(),gross:decimal,paye:decimal,employeeUif:decimal,employerUif:decimal,sdl:decimal,employeeBenefits:decimal,employerBenefits:decimal,calculationRef:z.string().optional()}).strict();
server.tool('payroll_reconcile_statutory_draft','Reconcile supplied ZAR payroll calculation amounts by employee/month. Does not calculate statutory rates, authenticate evidence or persist payroll.',{employeeCount:z.number().int().min(1).max(500),periods:z.array(z.string()).min(1).max(120),rows:z.array(payrollRow).max(60000)},call(reconcileDraft));
server.tool('payroll_evidence_checklist','Inventory opaque evidence references for employment, tax, benefits, CARB and gateways. Supplied references are never treated as verified.',{referenceIds:z.object({employment:z.string().optional(),bankOwnership:z.string().optional(),taxCalculation:z.string().optional(),benefits:z.string().optional(),carb:z.string().optional(),fastPass:z.string().optional(),eternalGateway:z.string().optional(),treatyEligibility:z.string().optional(),funding:z.string().optional(),approval:z.string().optional()}).strict()},call(evidenceChecklist));
const employeeRef=z.string().regex(/^EMP-[A-Z0-9-]{1,40}$/);
server.tool('payroll_onboarding_snapshot','Reconcile expected opaque employee references with the active roster; return aggregate CRM-reported gateway enrollment statuses only.',{expectedEmployeeRefs:z.array(employeeRef).max(500).optional()},call(input=>onboardingSnapshot(read(),input)));
server.tool('payroll_plan_intake','Prepare an unpersisted ZAR gross-pay intake digest for HR-approved employee references and explicit periods; no CRM mutation.',{employeeRefs:z.array(employeeRef).min(1).max(500),periods:z.array(z.string()).min(1).max(120),monthlyGross:decimal,currency:z.literal('ZAR')},call(planIntake));
const statutoryPeriod=z.object({period:z.string(),gross:decimal,uifRemuneration:decimal,sdlRemuneration:decimal,uifAlreadyRemitted:decimal}).strict();
server.tool('payroll_statutory_estimate','Estimate capped UIF and SDL using supplied eligible bases and contribution history. Distinguish prior-year back pay; PAYE remains unresolved.',{paymentPeriod:z.string(),periods:z.array(statutoryPeriod).min(1).max(120),uifEligible:z.boolean(),sdlLiable:z.boolean()},call(statutoryEstimate));
await server.connect(new StdioServerTransport());
