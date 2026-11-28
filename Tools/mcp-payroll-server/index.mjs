import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';
import { createCrmReader, rosterSummary, policySummary, previewGross } from './core.mjs';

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
await server.connect(new StdioServerTransport());
