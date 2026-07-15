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
const DEFAULT_AZURE_OPENAI_ENDPOINT = 'https://korehubservices.cognitiveservices.azure.com';
// Benjii Prime primary is gpt-5.5, with a client-side task router (below) that
// picks the best deployed model per request. No Opus/Claude fallback.
const AZURE_MODEL_LADDER = ['gpt-5.4-pro', 'gpt-4o-mini'];
const ANTHROPIC_MODEL_LADDER = ['claude-opus-4-8'];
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
// Defaults MUST be real deployments on the orchestrator's endpoint (koreoainew).
// Deployed interactive models there: 'gpt-5.5' (cap 100) and 'gpt-4o' (cap 50).
// Undeployed names (gpt-5-nano / gpt-5.3 / gpt-5-pro / claude-*) fail closed at
// call time, so every tier falls back to a deployed model unless overridden.
const MODEL_ROUTER = {
  default: () => process.env.AZURE_OPENAI_DEPLOYMENT || 'gpt-5.4-pro',
  coding: () => process.env.BENJII_MODEL_CODING || 'gpt-5.4-pro',
  reasoning: () => process.env.BENJII_MODEL_REASONING || 'gpt-5.4-pro',
  fast: () => process.env.BENJII_MODEL_FAST || 'gpt-4o-mini',
  premium: () => process.env.BENJII_MODEL_PREMIUM || process.env.ANTHROPIC_MODEL || 'gpt-5.4-pro',
};

const CODING_RE =
  /\b(code|coding|refactor|refactoring|compile|compiler|build error|stack ?trace|traceback|debug|bug ?fix|typescript|javascript|python|c#|csharp|dotnet|golang|rust|regex|unit ?test|pytest|xunit|jest|function|class |method|api endpoint|sql query|dockerfile|kubernetes yaml|git |pull request|diff)\b/i;
const REASONING_RE =
  /\b(deep|thoroughly|rigorous|prove|derive|analy[sz]e in depth|complex reasoning|architect|architecture|strategy|trade-?off|root cause|step by step|reason carefully|think hard)\b/i;
const FAST_RE =
  /\b(quick|quickly|tl;?dr|one[- ]liner|short answer|summar(y|ize|ise)|list |status|ping|health check|yes\/no)\b/i;
const PREMIUM_RE =
  /\b(opus|premium|deepest|maximum reasoning|max reasoning|hardest|most complex|highest quality|best model|world[- ]class analysis|sovereign review)\b/i;

/** Where a request is routed: which provider + which model/deployment. */
export interface RouteTarget {
  provider: 'azure-openai' | 'anthropic';
  model: string;
}

/** Route a request to the best model based on the latest user intent. */
function routeTarget(messages: LlmMessage[], cfg: LlmConfig): RouteTarget {
  const fallback: RouteTarget = { provider: cfg.provider, model: cfg.model };
  if ((process.env.BENJII_MODEL_ROUTER || '').toLowerCase() === 'off') return fallback;
  const text = messages
    .filter((m) => m.role === 'user')
    .map((m) => m.content || '')
    .join('\n')
    .slice(0, 4000);
  if (!text) return fallback;
  // Premium route — deepest reasoning via Claude Opus 4.8 ONLY when the
  // Anthropic key is present; otherwise fall through to the strongest deployed
  // Azure model (gpt-5.5) so the route never fails closed on config.
  if (PREMIUM_RE.test(text)) {
    if (process.env.ANTHROPIC_API_KEY) return { provider: 'anthropic', model: process.env.ANTHROPIC_MODEL || 'claude-opus-4-8' };
    return { provider: 'azure-openai', model: MODEL_ROUTER.reasoning() };
  }
  if (CODING_RE.test(text)) return { provider: 'azure-openai', model: MODEL_ROUTER.coding() };
  if (REASONING_RE.test(text)) return { provider: 'azure-openai', model: MODEL_ROUTER.reasoning() };
  if (FAST_RE.test(text)) return { provider: 'azure-openai', model: MODEL_ROUTER.fast() };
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

// ---------------------------------------------------------------------------
// Resilience: retry-with-backoff + failover across the deployed model fleet.
// A transient 429 / 5xx first retries the same deployment with jittered
// exponential backoff (honouring Retry-After); if it keeps failing, Benjii
// fails over to the next model in the chain so a single throttled/unavailable
// deployment never takes the orchestrator down. Non-retryable errors (e.g. a
// 400 bad request) propagate immediately — no pointless retries or failover.
// ---------------------------------------------------------------------------
const MAX_LLM_RETRIES = 3;
const AZURE_FAILOVER_TAIL = ['gpt-5.4-pro', 'gpt-4o-mini'];

class LlmHttpError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'LlmHttpError';
  }
}

function isRetryableStatus(status: number): boolean {
  return status === 429 || (status >= 500 && status <= 599);
}

function backoffMs(attempt: number): number {
  return Math.min(8_000, 500 * 2 ** attempt) + Math.floor(Math.random() * 250);
}

const sleep = (ms: number): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms));

/** Ordered failover chain: the routed model first, then env/default fallbacks (deduped). */
function azureFailoverChain(primary: string): string[] {
  if ((process.env.BENJII_MODEL_FAILOVER || '').toLowerCase() === 'off') return [primary];
  const envTail = (process.env.BENJII_MODEL_FALLBACKS || '')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
  const tail = envTail.length ? envTail : AZURE_FAILOVER_TAIL;
  return [...new Set([primary, ...tail])];
}

// Circuit breaker: quarantine a deployment after a retryable failure so failover
// stops hammering a throttled/unavailable model. Cleared on the next success.
const CIRCUIT = new Map<string, number>(); // deployment -> quarantined-until epoch ms
const BREAKER_COOLDOWN_MS = 30_000;
function breakerCooldownMs(): number {
  return Number(process.env.BENJII_BREAKER_COOLDOWN_MS) || BREAKER_COOLDOWN_MS;
}
function isQuarantined(model: string): boolean {
  const until = CIRCUIT.get(model);
  return until !== undefined && Date.now() < until;
}
function quarantine(model: string): void {
  CIRCUIT.set(model, Date.now() + breakerCooldownMs());
}
function clearBreaker(model: string): void {
  CIRCUIT.delete(model);
}

/** Snapshot of currently-quarantined deployments (for operator visibility). */
export function circuitSnapshot(): Array<{ model: string; quarantinedForMs: number }> {
  const now = Date.now();
  return [...CIRCUIT.entries()].filter(([, u]) => u > now).map(([model, u]) => ({ model, quarantinedForMs: u - now }));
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
  /** The model/deployment that actually served the response (after routing + failover). */
  model?: string;
  /** Token usage for this call, when the provider reports it. */
  usage?: { promptTokens: number; completionTokens: number; totalTokens: number };
}

export interface LlmConfig {
  provider: 'azure-openai' | 'anthropic';
  model: string;
  endpoint: string;
  apiVersion: string;
}

export function resolveLlmConfig(): LlmConfig {
  // MAIN MODEL: Benjii Prime + the prime-tier agents run Claude Opus 4.8 as the
  // primary model whenever an Anthropic key is provisioned (from the koreconfigsa
  // blob / env). An explicit BENJII_LLM_PROVIDER always wins; with no Anthropic
  // key we fail SAFE to the sovereign Azure OpenAI default (gpt-5.5) so the
  // orchestrator never fails closed on a missing key.
  const explicit = process.env.BENJII_LLM_PROVIDER as LlmConfig['provider'] | undefined;
  const provider: LlmConfig['provider'] =
    explicit || (process.env.ANTHROPIC_API_KEY ? 'anthropic' : 'azure-openai');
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
  private usageTotals = { promptTokens: 0, completionTokens: 0, totalTokens: 0, calls: 0 };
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

  private recordUsage(u: { promptTokens: number; completionTokens: number; totalTokens: number }): void {
    this.usageTotals.promptTokens += u.promptTokens;
    this.usageTotals.completionTokens += u.completionTokens;
    this.usageTotals.totalTokens += u.totalTokens;
    this.usageTotals.calls += 1;
  }

  /** Cumulative token usage for this client (session cost/telemetry). */
  getUsageTotals(): { promptTokens: number; completionTokens: number; totalTokens: number; calls: number } {
    return { ...this.usageTotals };
  }

  /**
   * Embed text with the deployed embeddings model (default text-embedding-3-large)
   * for semantic search. FAIL-OPEN: returns undefined on any error so callers can
   * fall back to keyword search rather than failing the request.
   */
  async embed(text: string): Promise<number[] | undefined> {
    if (this.cfg.provider !== 'azure-openai' || !text.trim()) return undefined;
    const deployment = process.env.AZURE_OPENAI_EMBEDDING_DEPLOYMENT || 'text-embedding-3-large';
    const url = `${this.cfg.endpoint}/openai/deployments/${deployment}/embeddings?api-version=${this.cfg.apiVersion}`;
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (process.env.AZURE_OPENAI_API_KEY) headers['api-key'] = process.env.AZURE_OPENAI_API_KEY;
      else if (process.env.AZURE_OPENAI_AD_TOKEN) headers['Authorization'] = `Bearer ${process.env.AZURE_OPENAI_AD_TOKEN}`;
      else headers['Authorization'] = `Bearer ${await this.getEntraToken()}`;
      const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify({ input: text }) });
      if (!res.ok) return undefined;
      const json = (await res.json()) as any;
      const vec = json?.data?.[0]?.embedding;
      return Array.isArray(vec) ? (vec as number[]) : undefined;
    } catch {
      return undefined;
    }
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
    const target = routeTarget(messages, this.cfg);
    if (target.provider === 'anthropic') {
      if (!process.env.ANTHROPIC_API_KEY) {
        throw new Error("LLM provider 'anthropic' is not configured. Set ANTHROPIC_API_KEY (see README).");
      }
      return this.chatAnthropic(messages, tools, target.model);
    }
    return this.chatAzureOpenAI(messages, tools, target.model);
  }

  private async chatAzureOpenAI(messages: LlmMessage[], tools: LlmTool[], deployment = this.cfg.model): Promise<LlmResponse> {
    const maxTokens = resolveMaxTokens();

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
      // gpt-5.x supports only the default temperature/top_p — omit them.
      max_completion_tokens: maxTokens,
    };

    // Resilient dispatch: retry-with-backoff per deployment, then fail over
    // across the fleet so one throttled/unavailable model never blocks Benjii.
    // A circuit breaker skips deployments recently seen failing (when a healthy
    // alternative exists) and is cleared on the next success.
    const chain = azureFailoverChain(deployment);
    const hasHealthy = chain.some((m) => !isQuarantined(m));
    let lastErr: unknown;
    for (const model of chain) {
      if (hasHealthy && isQuarantined(model)) continue;
      try {
        const res = await this.callAzureWithRetry(model, body);
        clearBreaker(model);
        return res;
      } catch (err) {
        lastErr = err;
        // Fail over only on retryable HTTP errors; propagate 4xx (e.g. 400) at once.
        if (!(err instanceof LlmHttpError) || !isRetryableStatus(err.status)) throw err;
        quarantine(model);
      }
    }
    throw lastErr instanceof Error ? lastErr : new Error('Azure OpenAI call failed');
  }

  /** POST to one Azure deployment with retry-on-429/5xx (honours Retry-After). */
  private async callAzureWithRetry(deployment: string, body: unknown): Promise<LlmResponse> {
    const url = `${this.cfg.endpoint}/openai/deployments/${deployment}/chat/completions?api-version=${this.cfg.apiVersion}`;
    let lastStatus = 0;
    let lastText = '';
    for (let attempt = 0; attempt <= MAX_LLM_RETRIES; attempt++) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (process.env.AZURE_OPENAI_API_KEY) {
        headers['api-key'] = process.env.AZURE_OPENAI_API_KEY;
      } else if (process.env.AZURE_OPENAI_AD_TOKEN) {
        headers['Authorization'] = `Bearer ${process.env.AZURE_OPENAI_AD_TOKEN}`;
      } else {
        headers['Authorization'] = `Bearer ${await this.getEntraToken()}`;
      }

      const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify(body) });
      if (res.ok) {
        const json = (await res.json()) as any;
        const choice = json.choices?.[0];
        const toolCalls: LlmToolCall[] = (choice?.message?.tool_calls ?? []).map((c: any) => ({
          id: c.id,
          name: c.function.name,
          arguments: safeParse(c.function.arguments),
        }));
        const usage = json.usage
          ? {
              promptTokens: Number(json.usage.prompt_tokens ?? 0),
              completionTokens: Number(json.usage.completion_tokens ?? 0),
              totalTokens: Number(json.usage.total_tokens ?? 0),
            }
          : undefined;
        if (usage) this.recordUsage(usage);
        return {
          content: choice?.message?.content ?? '',
          toolCalls,
          finishReason: choice?.finish_reason ?? 'stop',
          model: (json.model as string) ?? deployment,
          usage,
        };
      }
      lastStatus = res.status;
      lastText = await res.text();
      if (!isRetryableStatus(res.status) || attempt === MAX_LLM_RETRIES) break;
      const retryAfter = Number(res.headers.get('retry-after'));
      await sleep(Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter * 1000 : backoffMs(attempt));
    }
    throw new LlmHttpError(lastStatus, `Azure OpenAI ${lastStatus} (${deployment}): ${lastText}`);
  }

  private async chatAnthropic(messages: LlmMessage[], tools: LlmTool[], model = this.cfg.model): Promise<LlmResponse> {
    const azureAnthropicEndpoint = (
      process.env.AZURE_ANTHROPIC_ENDPOINT || process.env.ANTHROPIC_ENDPOINT || ''
    ).replace(/\/$/, '');
    const url = azureAnthropicEndpoint
      ? `${azureAnthropicEndpoint}/anthropic/v1/messages`
      : 'https://api.anthropic.com/v1/messages';
    const system = messages.filter((m) => m.role === 'system').map((m) => m.content).join('\n\n');
    const convo = messages.filter((m) => m.role !== 'system');

    const body = {
      model,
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

    let res!: Awaited<ReturnType<typeof fetch>>;
    let lastText = '';
    for (let attempt = 0; attempt <= MAX_LLM_RETRIES; attempt++) {
      res = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-api-key': process.env.ANTHROPIC_API_KEY!,
          'anthropic-version': process.env.AZURE_ANTHROPIC_VERSION || '2023-06-01',
        },
        body: JSON.stringify(body),
      });
      if (res.ok) break;
      lastText = await res.text();
      if (!isRetryableStatus(res.status) || attempt === MAX_LLM_RETRIES) {
        throw new Error(`Anthropic ${res.status}: ${lastText}`);
      }
      const retryAfter = Number(res.headers.get('retry-after'));
      await sleep(Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter * 1000 : backoffMs(attempt));
    }
    const json = (await res.json()) as any;
    const toolCalls: LlmToolCall[] = [];
    let content = '';
    for (const block of json.content ?? []) {
      if (block.type === 'text') content += block.text;
      else if (block.type === 'tool_use')
        toolCalls.push({ id: block.id, name: block.name, arguments: block.input ?? {} });
    }
    return { content, toolCalls, finishReason: json.stop_reason ?? 'end_turn', model: (json.model as string) ?? model };
  }
}

function safeParse(s: string): Record<string, unknown> {
  try {
    return JSON.parse(s);
  } catch {
    return {};
  }
}
