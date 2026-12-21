import { randomUUID } from 'node:crypto';
import { McpManager } from '../mcp/manager.js';
import { LlmClient, LlmMessage } from './llm.js';
import { BenjiiPersona } from './benjii-persona.js';
import { ResolvedWorkspace } from './workspace.js';
import { buildToolSchemas, dispatchTool, ToolContext } from './tools.js';

export interface OrchestratorStep {
  type: 'thought' | 'tool-call' | 'tool-result' | 'answer' | 'error';
  content: string;
  tool?: string;
  ok?: boolean;
}

export interface RunHandle {
  correlationId: string;
  onStep: (step: OrchestratorStep) => void;
  confirm: ToolContext['confirm'];
}

/**
 * The Benjii Quantum Sovereign Orchestrator engine.
 *
 * Combines:
 *   - the REAL Benjii persona (loaded from .github/agents/benjii.agent.md)
 *   - a Devin-style autonomous skillset (plan -> act -> observe over the toolset)
 *   - the full live KoreNet MCP mesh + local host tools (files/terminal/git)
 *   - both workspaces: the repo AND the shared korenet_root folder ('guy').
 */
export class BenjiiOrchestrator {
  private readonly persona: BenjiiPersona;
  private readonly mcp: McpManager;
  private readonly llm: LlmClient;
  private readonly workspaces: ResolvedWorkspace[];
  private readonly maxSteps: number;
  private history: LlmMessage[] = [];

  constructor(opts: {
    persona: BenjiiPersona;
    mcp: McpManager;
    llm: LlmClient;
    workspaces: ResolvedWorkspace[];
    maxSteps?: number;
  }) {
    this.persona = opts.persona;
    this.mcp = opts.mcp;
    this.llm = opts.llm;
    this.workspaces = opts.workspaces;
    this.maxSteps = opts.maxSteps ?? 40;
    this.history.push({ role: 'system', content: this.buildSystem() });
  }

  private buildSystem(): string {
    const wsLines = this.workspaces
      .map((w) => `  - ${w.id} (${w.label}) → ${w.path || '(unset)'}${w.exists ? '' : '  [NOT FOUND — ask operator to set the path]'}${w.collaborators ? `  [shared with ${w.collaborators.join(', ')}]` : ''}`)
      .join('\n');
    return [
      this.persona.systemPrompt,
      '',
      '### Connected workspaces',
      wsLines,
      '',
      'When the task touches shared work, read the korenet_root folder first to stay in sync with guy before writing.',
    ].join('\n');
  }

  /** Devin-style autonomous run: iterate tool calls until Benjii produces a final answer. */
  async run(userMessage: string, handle: RunHandle): Promise<string> {
    this.history.push({ role: 'user', content: userMessage });
    const ctx: ToolContext = {
      mcp: this.mcp,
      workspaces: this.workspaces,
      llm: this.llm,
      confirm: handle.confirm,
      correlationId: handle.correlationId,
      emit: (e) => handle.onStep({ type: e.level === 'error' ? 'error' : 'thought', content: e.message }),
    };
    const tools = buildToolSchemas(this.mcp);

    for (let step = 0; step < this.maxSteps; step++) {
      let resp;
      try {
        resp = await this.llm.chat(this.history, tools);
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        handle.onStep({ type: 'error', content: message });
        return `LLM error: ${message}`;
      }

      if (resp.content) handle.onStep({ type: 'thought', content: resp.content });

      if (!resp.toolCalls.length) {
        this.history.push({ role: 'assistant', content: resp.content });
        handle.onStep({ type: 'answer', content: resp.content });
        return resp.content;
      }

      // Record the assistant's tool-call turn.
      this.history.push({ role: 'assistant', content: resp.content, toolCalls: resp.toolCalls });

      for (const call of resp.toolCalls) {
        handle.onStep({ type: 'tool-call', tool: call.name, content: JSON.stringify(call.arguments) });
        const result = await dispatchTool(call.name, call.arguments, ctx);
        handle.onStep({ type: 'tool-result', tool: call.name, ok: result.ok, content: result.output });
        this.history.push({
          role: 'tool',
          toolCallId: call.id,
          content: result.output.slice(0, 20_000),
        });
      }
    }

    const msg = `Reached the ${this.maxSteps}-step limit without a final answer.`;
    handle.onStep({ type: 'error', content: msg });
    return msg;
  }

  reset(): void {
    this.history = [{ role: 'system', content: this.buildSystem() }];
  }

  static newCorrelationId(): string {
    return randomUUID();
  }
}
