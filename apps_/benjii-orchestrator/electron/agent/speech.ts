/**
 * Voice for Benjii Prime + every agent it drives — Text-to-Speech and
 * Speech-to-Text via OpenAI models on the sovereign Azure OpenAI / Foundry
 * deployment (NO browser-only fallback; the doctrine model path is used).
 *
 *   TTS: gpt-4o-mini-tts   -> {endpoint}/openai/deployments/{tts}/audio/speech
 *   STT: whisper           -> {endpoint}/openai/deployments/{stt}/audio/transcriptions
 *
 * Auth mirrors electron/agent/llm.ts exactly (api-key / static AD token / Entra
 * token via DefaultAzureCredential — nothing hardcoded). Endpoint + deployments
 * are env-overridable. FAIL-CLOSED: a missing/unreachable endpoint throws rather
 * than fabricating audio/text.
 *
 * Config (env):
 *   BENJII_SPEECH_ENDPOINT   Azure OpenAI endpoint (default: AZURE_OPENAI_ENDPOINT
 *                            or https://koreoainew.openai.azure.com)
 *   BENJII_TTS_DEPLOYMENT    default 'gpt-4o-mini-tts'
 *   BENJII_TTS_VOICE         default 'alloy'
 *   BENJII_STT_DEPLOYMENT    default 'whisper'
 *   AZURE_OPENAI_API_VERSION default '2025-04-01-preview'
 */
import { DefaultAzureCredential } from '@azure/identity';

const COGNITIVE_SERVICES_SCOPE = 'https://cognitiveservices.azure.com/.default';
const DEFAULT_ENDPOINT = 'https://koreoainew.openai.azure.com';
const DEFAULT_TTS_DEPLOYMENT = 'gpt-4o-mini-tts';
const DEFAULT_STT_DEPLOYMENT = 'whisper';
const DEFAULT_VOICE = 'alloy';
const DEFAULT_API_VERSION = '2025-04-01-preview';

let credential: DefaultAzureCredential | undefined;
let cachedToken: { token: string; expiresOnTimestamp: number } | undefined;

function endpoint(): string {
  return (process.env.BENJII_SPEECH_ENDPOINT || process.env.AZURE_OPENAI_ENDPOINT || DEFAULT_ENDPOINT).replace(/\/$/, '');
}

function apiVersion(): string {
  return process.env.AZURE_OPENAI_API_VERSION || DEFAULT_API_VERSION;
}

/** Same auth precedence as the LLM client: api-key -> static AD token -> Entra. */
async function authHeaders(): Promise<Record<string, string>> {
  if (process.env.AZURE_OPENAI_API_KEY) return { 'api-key': process.env.AZURE_OPENAI_API_KEY };
  if (process.env.AZURE_OPENAI_AD_TOKEN) return { Authorization: `Bearer ${process.env.AZURE_OPENAI_AD_TOKEN}` };
  const now = Date.now();
  if (!cachedToken || cachedToken.expiresOnTimestamp - now < 60_000) {
    credential ??= new DefaultAzureCredential();
    const res = await credential.getToken(COGNITIVE_SERVICES_SCOPE);
    if (!res?.token) {
      throw new Error(
        'Speech: could not obtain an Entra token for Azure OpenAI. Sign in with `az login`, run under Managed/Workload Identity, or set AZURE_OPENAI_API_KEY.',
      );
    }
    cachedToken = { token: res.token, expiresOnTimestamp: res.expiresOnTimestamp ?? now + 300_000 };
  }
  return { Authorization: `Bearer ${cachedToken.token}` };
}

export interface TtsResult {
  audioBase64: string;
  mimeType: string;
}

/**
 * Synthesize speech from text with gpt-4o-mini-tts. Returns base64 MP3 for the
 * renderer to play. FAIL-CLOSED on any non-2xx.
 */
export async function synthesizeSpeech(text: string, voice?: string): Promise<TtsResult> {
  const clean = (text || '').trim();
  if (!clean) throw new Error('Speech.tts: empty text');
  const deployment = process.env.BENJII_TTS_DEPLOYMENT || DEFAULT_TTS_DEPLOYMENT;
  const url = `${endpoint()}/openai/deployments/${encodeURIComponent(deployment)}/audio/speech?api-version=${apiVersion()}`;
  const headers = { ...(await authHeaders()), 'Content-Type': 'application/json' };
  const body = JSON.stringify({
    model: deployment,
    input: clean.slice(0, 4000),
    voice: voice || process.env.BENJII_TTS_VOICE || DEFAULT_VOICE,
    response_format: 'mp3',
  });
  const res = await fetch(url, { method: 'POST', headers, body });
  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    throw new Error(`Speech.tts HTTP ${res.status}: ${detail.slice(0, 300)}`);
  }
  const buf = Buffer.from(await res.arrayBuffer());
  return { audioBase64: buf.toString('base64'), mimeType: 'audio/mpeg' };
}

/**
 * Transcribe audio to text with whisper. `audioBase64` is the recorded clip
 * (e.g. webm/opus or wav) from the renderer; `mimeType` names its format.
 * FAIL-CLOSED on any non-2xx.
 */
export async function transcribeAudio(audioBase64: string, mimeType: string): Promise<{ text: string }> {
  if (!audioBase64) throw new Error('Speech.stt: empty audio');
  const deployment = process.env.BENJII_STT_DEPLOYMENT || DEFAULT_STT_DEPLOYMENT;
  const url = `${endpoint()}/openai/deployments/${encodeURIComponent(deployment)}/audio/transcriptions?api-version=${apiVersion()}`;
  const ext = mimeType.includes('wav') ? 'wav' : mimeType.includes('mp4') || mimeType.includes('mpeg') ? 'mp3' : 'webm';
  const bytes = Buffer.from(audioBase64, 'base64');
  const form = new FormData();
  form.append('file', new Blob([bytes], { type: mimeType || 'audio/webm' }), `clip.${ext}`);
  form.append('model', deployment);
  const res = await fetch(url, { method: 'POST', headers: await authHeaders(), body: form });
  if (!res.ok) {
    const detail = await res.text().catch(() => '');
    throw new Error(`Speech.stt HTTP ${res.status}: ${detail.slice(0, 300)}`);
  }
  const j = (await res.json()) as { text?: string };
  return { text: (j.text || '').trim() };
}
