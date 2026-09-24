import { McpManager } from '../mcp/manager.js';
import { LlmClient, LlmMessage, LlmTool } from './llm.js';
import { HOST_TOOLS, dispatchTool, ToolContext } from './tools.js';
import { BenjiiSubAgent, buildAgentSystemPrompt } from './subagents.js';

/** Host tools every delegated agent may use (read-only local hands). */
const READONLY_HOST_TOOLS = ['read_file', 'list_dir'];

export interface AgentTaskOptions {
  agent: BenjiiSubAgent;
  task: string;
  llm: LlmClient;
  ctx: ToolContext;
  /** Devin mode grants the full host toolset (write/terminal/git) — still gated. */
  devin?: boolean;
  maxSteps?: number;
}

export interface AgentTaskResult {
  agent: string;
  answer: string;
  steps: number;
}

/**
 * Run a scoped, bounded plan → act → observe loop AS the given agent, restricted
 * to that agent's own MCP toolsets. Used by Benjii Prime's `route_to_agent`
 * command and by KoreNet Prime's Devin autonomous-engineering capability.
 *
 * Fail-closed: the agent inherits the same operator-confirm gate; any gated mesh
 * tool or out-of-repo write still prompts the operator via ctx.confirm.
 */
export async function runAgentTask(opts: AgentTaskOptions): Promise<AgentTaskResult> {
  const { agent, task, llm, ctx } = opts;
  const maxSteps = opts.maxSteps ?? (opts.devin ? 24 : 12);

  // Tool set = the agent's MCP servers, encoded as `${serverId}__${tool}`.
  const meshTools: LlmTool[] = ctx.mcp
    .allTools()
    .filter((t) => agent.toolsets.includes(t.serverId))
    .map((t) => ({
      name: `${t.serverId}__${t.name}`,
      description: `[${t.serverLabel}${t.gated ? ' • GATED' : ''}] ${t.description}`,
      parameters: (t.inputSchema as object) ?? { type: 'object', properties: {} },
    }));

  // Devin-capable agents (KoreNet Prime) get the full local hands; others read-only.
  const hostNames = opts.devin || agent.devinCapable ? Object.keys(HOST_TOOLS) : READONLY_HOST_TOOLS;
  const hostTools = hostNames.filter((n) => HOST_TOOLS[n]).map((n) => HOST_TOOLS[n].schema);
  const tools = [...hostTools, ...meshTools];

  const history: LlmMessage[] = [
    { role: 'system', content: buildAgentSystemPrompt(agent) },
    { role: 'user', content: task },
  ];

  ctx.emit({ level: 'info', message: `↳ delegating to ${agent.name} (${tools.length} scoped tools)` });

  for (let step = 0; step < maxSteps; step++) {
    let resp;
    try {
      resp = await llm.chat(history, tools);
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      return { agent: agent.name, answer: `[${agent.name}] LLM error: ${message}`, steps: step };
    }

    if (!resp.toolCalls.length) {
      return { agent: agent.name, answer: resp.content || '(no output)', steps: step };
    }

    history.push({ role: 'assistant', content: resp.content, toolCalls: resp.toolCalls });
    for (const call of resp.toolCalls) {
      const result = await dispatchTool(call.name, call.arguments, ctx);
      history.push({ role: 'tool', toolCallId: call.id, content: result.output.slice(0, 12_000) });
    }
  }

  return {
    agent: agent.name,
    answer: `[${agent.name}] reached the ${maxSteps}-step delegation limit without a final answer.`,
    steps: maxSteps,
  };
}
