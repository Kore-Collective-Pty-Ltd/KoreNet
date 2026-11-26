// LICK signature sample (node) — agent-standardbank
import { createHmac, randomUUID } from 'node:crypto';
const KEY = process.env.LICK_KEY_STANDARDBANK; // Key Vault ref, never inline
export function lickHeaders(body) {
  const ts = Date.now().toString(), nonce = randomUUID();
  const sig = createHmac('sha256', KEY).update(`${ts}.${nonce}.${body}`).digest('hex');
  return { 'X-Kore-LICK-Signature': sig, 'X-Kore-LICK-Timestamp': ts, 'X-Kore-LICK-Nonce': nonce };
}
