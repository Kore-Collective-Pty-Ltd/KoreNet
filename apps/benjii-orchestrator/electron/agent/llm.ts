/**
 * Provider-agnostic LLM client with tool-calling, used by both the Benjii
 * orchestrator and the Devin skillset.
 *
 * Providers (selected via BENJII_LLM_PROVIDER):
 *   - 'azure-openai' (default): Azure OpenAI / Microsoft Foundry deployment.
 *       Auth precedence (no secret required for the default path):
 *         1. AZURE_OPENAI_API_KEY               (static key, if provided)
 *         2. AZURE_OPENAI_AD_TOKEN              (pre-minted bearer, if provided)
 *         3. Entra token via DefaultAzureCredential (az login / Managed /
 *            Workload Identity) — the SOVEREIGN default. Nothing hardcoded.
 *       env: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_DEPLOYMENT, AZURE_OPENAI_API_VERSION
 *   - 'anthropic': Anthropic Claude.
 *       env: ANTHROPIC_API_KEY, ANTHROPIC_MODEL
 *
 * Static secrets are read from the environment ONLY. The default path mints a
 * short-lived Entra token at runtime and holds it in memory — nothing is
 * persisted or hardcoded.
 */
import { DefaultAzureCredential } from '@azure/identity';

/**
 * Non-secret defaults for the KoreNet sovereign deployment. These are plain
 * resource identifiers (NOT secrets). Every value is overridable via env.
 *
 * Model ladders are NEWEST-first: Benjii auto-upgrades to the newest known model
 * for its provider. As new models ship, prepend their id here (or set the env
 * override) and the whole fleet moves up automatically — no code change at the
 * call sites.
 */
const DEFAULT_AZURE_OPENAI_ENDPOINT = 'https://koreoainew.openai.azure.com';
// Benjii Prime primary is gpt-5.5, with a client-side task router (below) that
// picks the best deployed model per request. No Opus/Claude fallback.
const AZURE_MODEL_LADDER = ['gpt-5.5'];
const ANTHROPIC_MODEL_LADDER = ['gpt-5.5'];
const DEFAULT_AZURE_OPENAI_DEPLOYMENT = AZURE_MODEL_LADDER[0];
const DEFAULT_AZURE_OPENAI_API_VERSION = '2025-04-01-preview';
const COGNITIVE_SERVICES_SCOPE = 'https://cognitiveservices.azure.com/.default';

// Generation-parameter bounds (kept within provider limits). gpt-5.x reasoning
// models support only the DEFAULT temperature/top_p, so those are NOT sent —
// only the output-token cap is tunable.
const MAX_OUTPUT_TOKENS_CEILING = 128_000;
const DEFAULT_MAX_TOKENS = 16_384;

// ---------------------------------------------------------------------------
// Client-side MODEL ROUTER. Azure's managed `model-router` isn't available on
// this account, so Benjii routes per-request across the deployed Azure OpenAI
// deployments (names below MUST match real deployments on koreoainew). Each
// class is env-overridable; set BENJII_MODEL_ROUTER=off to pin the default.
// ---------------------------------------------------------------------------
const MODEL_ROUTER = {
  default: () => process.env.AZURE_OPENAI_DEPLOYMENT || 'gpt-5.5',
  coding: () => process.env.BENJII_MODEL_CODING || 'gpt-5.3', // gpt-5.3-codex
  reasoning: () => process.env.BENJII_MODEL_REASONING || 'gpt-5-pro',
  fast: () => process.env.BENJII_MODEL_FAST || 'gpt-5-nano',
};

const CODING_RE =
  /\b(code|coding|refactor|refactoring|compile|compiler|build error|stack ?trace|traceback|debug|bug ?fix|typescript|javascript|python|c#|csharp|dotnet|golang|rust|regex|unit ?test|pytest|xunit|jest|function|class |method|api endpoint|sql query|dockerfile|kubernetes yaml|git |pull request|diff)\b/i;
const REASONING_RE =
  /\b(deep|thoroughly|rigorous|prove|derive|analy[sz]e in depth|complex reasoning|architect|architecture|strategy|trade-?off|root cause|step by step|reason carefully|think hard)\b/i;
const FAST_RE =
  /\b(quick|quickly|tl;?dr|one[- ]liner|short answer|summar(y|ize|ise)|list |status|ping|health check|yes\/no)\b/i;

/** Route a request to the best deployed model based on the latest user intent. */
function routeDeployment(messages: LlmMessage[], fallback: string): string {
  if ((process.env.BENJII_MODEL_ROUTER || '').toLowerCase() === 'off') return fallback;
  const text = messages
    .filter((m) => m.role === 'user')
    .map((m) => m.content || '')
    .join('\n')
    .slice(0, 4000);
  if (!text) return fallback;
  if (CODING_RE.test(text)) return MODEL_ROUTER.coding();
  if (REASONING_RE.test(text)) return MODEL_ROUTER.reasoning();
  if (FAST_RE.test(text)) return MODEL_ROUTER.fast();
  return fallback;
}

function clamp(n: number, lo: number, hi: number): number {
  if (!Number.isFinite(n)) return lo;
  return Math.min(hi, Math.max(lo, n));
}

/** Resolve the output-token cap from env, clamped within provider bounds. */
function resolveMaxTokens(): number {
  return clamp(Number(process.env.BENJII_MAX_TOKENS) || DEFAULT_MAX_TOKENS, 1, MAX_OUTPUT_TOKENS_CEILING);
}

/** The provider's model ladder (newest first) — for operator visibility / auto-upgrade. */
export function llmModelLadder(provider: 'azure-openai' | 'anthropic'): string[] {
  return provider === 'anthropic' ? ANTHROPIC_MODEL_LADDER : AZURE_MODEL_LADDER;
}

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
  endpoint: string;
  apiVersion: string;
}

export function resolveLlmConfig(): LlmConfig {
  const provider = (process.env.BENJII_LLM_PROVIDER as LlmConfig['provider']) || 'azure-openai';
  // Auto-upgrade: use the env override if given, else the NEWEST model in the ladder.
  const model =
    provider === 'anthropic'
      ? process.env.ANTHROPIC_MODEL || ANTHROPIC_MODEL_LADDER[0]
      : process.env.AZURE_OPENAI_DEPLOYMENT || AZURE_MODEL_LADDER[0];
  const endpoint = (process.env.AZURE_OPENAI_ENDPOINT || DEFAULT_AZURE_OPENAI_ENDPOINT).replace(/\/$/, '');
  const apiVersion = process.env.AZURE_OPENAI_API_VERSION || DEFAULT_AZURE_OPENAI_API_VERSION;
  return { provider, model, endpoint, apiVersion };
}

export class LlmClient {
  private readonly cfg: LlmConfig;
  private credential?: DefaultAzureCredential;
  private cachedToken?: { token: string; expiresOnMs: number };
  constructor(cfg = resolveLlmConfig()) {
    this.cfg = cfg;
  }

  isConfigured(): boolean {
    if (this.cfg.provider === 'anthropic') return !!process.env.ANTHROPIC_API_KEY;
    // Azure OpenAI: an endpoint is always resolved (default or env). Auth is
    // satisfied by a static key, a pre-minted token, OR — the sovereign default
    // — an Entra token minted at runtime via DefaultAzureCredential. The last
    // path is available whenever the process can obtain a credential (az login,
    // Managed Identity, Workload Identity), so we report configured and surface
    // any credential failure at call time with a clear message.
    return !!this.cfg.endpoint;
  }

  /** How the Azure OpenAI call will authenticate — for operator visibility. */
  get authMode(): 'api-key' | 'static-token' | 'entra' | 'anthropic-key' | 'unconfigured' {
    if (this.cfg.provider === 'anthropic') return process.env.ANTHROPIC_API_KEY ? 'anthropic-key' : 'unconfigured';
    if (process.env.AZURE_OPENAI_API_KEY) return 'api-key';
    if (process.env.AZURE_OPENAI_AD_TOKEN) return 'static-token';
    return 'entra';
  }

  get config(): LlmConfig {
    return this.cfg;
  }

  /** Mint (and cache) a short-lived Entra bearer for the Cognitive Services scope. */
  private async getEntraToken(): Promise<string> {
    const now = Date.now();
    if (this.cachedToken && this.cachedToken.expiresOnMs - now > 60_000) {
      return this.cachedToken.token;
    }
    this.credential ??= new DefaultAzureCredential();
    const res = await this.credential.getToken(COGNITIVE_SERVICES_SCOPE);
    if (!res?.token) {
      throw new Error(
        'Could not obtain an Entra token for Azure OpenAI. Sign in with `az login`, or run under a Managed/Workload Identity, or set AZURE_OPENAI_API_KEY.',
      );
    }
    this.cachedToken = { token: res.token, expiresOnMs: res.expiresOnTimestamp ?? now + 300_000 };
    return res.token;
  }

  async chat(messages: LlmMessage[], tools: LlmTool[]): Promise<LlmResponse> {
    if (this.cfg.provider === 'anthropic') {
      if (!process.env.ANTHROPIC_API_KEY) {
        throw new Error("LLM provider 'anthropic' is not configured. Set ANTHROPIC_API_KEY (see README).");
      }
      return this.chatAnthropic(messages, tools);
    }
    return this.chatAzureOpenAI(messages, tools);
  }

  private async chatAzureOpenAI(messages: LlmMessage[], tools: LlmTool[]): Promise<LlmResponse> {
    const endpoint = this.cfg.endpoint;
    // Client-side router: pick the best deployed model for this request; the
    // configured model (env/ladder) is the fallback when no class matches.
    const deployment = routeDeployment(messages, this.cfg.model);
    const apiVersion = this.cfg.apiVersion;
    const url = `${endpoint}/openai/deployments/${deployment}/chat/completions?api-version=${apiVersion}`;
    const maxTokens = resolveMaxTokens();

    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (process.env.AZURE_OPENAI_API_KEY) {
      headers['api-key'] = process.env.AZURE_OPENAI_API_KEY;
    } else if (process.env.AZURE_OPENAI_AD_TOKEN) {
      headers['Authorization'] = `Bearer ${process.env.AZURE_OPENAI_AD_TOKEN}`;
    } else {
      headers['Authorization'] = `Bearer ${await this.getEntraToken()}`;
    }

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
      // gpt-5.5 supports only the default temperature/top_p — omit them.
      max_completion_tokens: maxTokens,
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
      max_tokens: resolveMaxTokens(),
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
