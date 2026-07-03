/**
 * Provider-agnostic LLM client with tool-calling, used by both the Benjii
 * orchestrator and the Devin skillset.
 *
 * Providers (selected via BENJII_LLM_PROVIDER):
 *   - 'azure-openai' (default): Azure OpenAI / Microsoft Foundry deployment.
 *       env: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_DEPLOYMENT, AZURE_OPENAI_API_KEY
 *            (or AZURE_OPENAI_AD_TOKEN for Entra auth), AZURE_OPENAI_API_VERSION
 *   - 'anthropic': Anthropic Claude.
 *       env: ANTHROPIC_API_KEY, ANTHROPIC_MODEL
 *
 * Secrets are read from the environment ONLY (Key Vault / Workload Identity
 * injected). Nothing is hardcoded.
 */

export interface LlmTool {
  name: string;
  description: string;
  parameters: unknown; // JSON schema
}

export interface LlmMessage {
  role: 'system' | 'user' | 'assistant' | 'tool';
  content: string;
  toolCallId?: string;
  toolCalls?: LlmToolCall[];
}

export interface LlmToolCall {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
}

export interface LlmResponse {
  content: string;
  toolCalls: LlmToolCall[];
  finishReason: string;
}

export interface LlmConfig {
  provider: 'azure-openai' | 'anthropic';
  model: string;
}

export function resolveLlmConfig(): LlmConfig {
  const provider = (process.env.BENJII_LLM_PROVIDER as LlmConfig['provider']) || 'azure-openai';
  const model =
    provider === 'anthropic'
      ? process.env.ANTHROPIC_MODEL || 'claude-opus-4-20250514'
      : process.env.AZURE_OPENAI_DEPLOYMENT || 'gpt-4o';
  return { provider, model };
}

export class LlmClient {
  private readonly cfg: LlmConfig;
  constructor(cfg = resolveLlmConfig()) {
    this.cfg = cfg;
  }

  isConfigured(): boolean {
    if (this.cfg.provider === 'anthropic') return !!process.env.ANTHROPIC_API_KEY;
    return (
      !!process.env.AZURE_OPENAI_ENDPOINT &&
      (!!process.env.AZURE_OPENAI_API_KEY || !!process.env.AZURE_OPENAI_AD_TOKEN)
    );
  }

  get config(): LlmConfig {
    return this.cfg;
  }

  async chat(messages: LlmMessage[], tools: LlmTool[]): Promise<LlmResponse> {
    if (!this.isConfigured()) {
      throw new Error(
        `LLM provider '${this.cfg.provider}' is not configured. Set the required environment variables (see README).`,
      );
    }
    return this.cfg.provider === 'anthropic'
      ? this.chatAnthropic(messages, tools)
      : this.chatAzureOpenAI(messages, tools);
  }

  private async chatAzureOpenAI(messages: LlmMessage[], tools: LlmTool[]): Promise<LlmResponse> {
    const endpoint = process.env.AZURE_OPENAI_ENDPOINT!.replace(/\/$/, '');
    const deployment = this.cfg.model;
    const apiVersion = process.env.AZURE_OPENAI_API_VERSION || '2024-08-01-preview';
    const url = `${endpoint}/openai/deployments/${deployment}/chat/completions?api-version=${apiVersion}`;

    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (process.env.AZURE_OPENAI_API_KEY) headers['api-key'] = process.env.AZURE_OPENAI_API_KEY;
    else headers['Authorization'] = `Bearer ${process.env.AZURE_OPENAI_AD_TOKEN}`;

    const body = {
      messages: messages.map((m) => ({
        role: m.role,
        content: m.content,
        tool_call_id: m.toolCallId,
        tool_calls: m.toolCalls?.map((c) => ({
          id: c.id,
          type: 'function',
          function: { name: c.name, arguments: JSON.stringify(c.arguments) },
        })),
      })),
      tools: tools.map((t) => ({
        type: 'function',
        function: { name: t.name, description: t.description, parameters: t.parameters },
      })),
      tool_choice: tools.length ? 'auto' : undefined,
      temperature: 0.2,
    };

    const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify(body) });
    if (!res.ok) throw new Error(`Azure OpenAI ${res.status}: ${await res.text()}`);
    const json = (await res.json()) as any;
    const choice = json.choices?.[0];
    const toolCalls: LlmToolCall[] = (choice?.message?.tool_calls ?? []).map((c: any) => ({
      id: c.id,
      name: c.function.name,
      arguments: safeParse(c.function.arguments),
    }));
    return {
      content: choice?.message?.content ?? '',
      toolCalls,
      finishReason: choice?.finish_reason ?? 'stop',
    };
  }

  private async chatAnthropic(messages: LlmMessage[], tools: LlmTool[]): Promise<LlmResponse> {
    const url = 'https://api.anthropic.com/v1/messages';
    const system = messages.filter((m) => m.role === 'system').map((m) => m.content).join('\n\n');
    const convo = messages.filter((m) => m.role !== 'system');

    const body = {
      model: this.cfg.model,
      max_tokens: 4096,
      system,
      tools: tools.map((t) => ({ name: t.name, description: t.description, input_schema: t.parameters })),
      messages: convo.map((m) => {
        if (m.role === 'tool') {
          return {
            role: 'user',
            content: [{ type: 'tool_result', tool_use_id: m.toolCallId, content: m.content }],
          };
        }
        if (m.toolCalls?.length) {
          return {
            role: 'assistant',
            content: m.toolCalls.map((c) => ({
              type: 'tool_use',
              id: c.id,
              name: c.name,
              input: c.arguments,
            })),
          };
        }
        return { role: m.role, content: m.content };
      }),
    };

    const res = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-api-key': process.env.ANTHROPIC_API_KEY!,
        'anthropic-version': '2023-06-01',
      },
      body: JSON.stringify(body),
    });
    if (!res.ok) throw new Error(`Anthropic ${res.status}: ${await res.text()}`);
    const json = (await res.json()) as any;
    const toolCalls: LlmToolCall[] = [];
    let content = '';
    for (const block of json.content ?? []) {
      if (block.type === 'text') content += block.text;
      else if (block.type === 'tool_use')
        toolCalls.push({ id: block.id, name: block.name, arguments: block.input ?? {} });
    }
    return { content, toolCalls, finishReason: json.stop_reason ?? 'end_turn' };
  }
}

function safeParse(s: string): Record<string, unknown> {
  try {
    return JSON.parse(s);
  } catch {
    return {};
  }
}
