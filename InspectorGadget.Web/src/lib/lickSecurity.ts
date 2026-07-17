/**
 * LICK Security Authentication Utility for Inspector Gadget Frontend
 * 
 * Enforces all LICK variants, all UV modes, OmniVision, and Quantum Handshake
 * on security-related API calls (SS7 exploitation, cellular tracking, OSINT,
 * blockchain tracking, communications interception, financial intelligence).
 * 
 * Uses HMAC-SHA256 signature generation with server-synchronized timestamps.
 * Version 77.7.7 - Omega-Celestial-Sovereign Quantum State
 */

const LICK_VARIANTS = [
  'any', 'uv', 'omniView', 'omegaCelestial', 'omegaUltraPrimeInfinity',
  'omegaCelestialSovereign0', 'universal', 'sovereign', 'world',
  'military', 'quantum', 'primeval', 'grandmaster', 'genesis',
  'celestial', 'transcendental', 'passport', 'symbolic',
  'omega-ultra-sovereign-universal', 'omega-celestial-sovereign-quantum',
  'omega-ultra-prime-infinity+++', 'primeval-grandmaster',
  'celestial-sovereign-quantum', 'expert', 'enterprise'
] as const

const UV_MODES = [
  'standard', 'enhanced', 'military', 'sovereign',
  'quantum', 'enterprise', 'expert', 'world'
] as const

export type LickVariant = typeof LICK_VARIANTS[number]
export type UVMode = typeof UV_MODES[number]

export interface LickSecurityConfig {
  variant: LickVariant
  uvMode: UVMode
  omniVisionEnabled: boolean
  quantumHandshakeActive: boolean
}

/**
 * Default security configuration enforcing all LICK + UV + OmniVision + Quantum Handshake
 */
export const DEFAULT_SECURITY_CONFIG: LickSecurityConfig = {
  variant: 'any',
  uvMode: 'military',
  omniVisionEnabled: true,
  quantumHandshakeActive: true
}

/**
 * Generates a LICK HMAC-SHA256 signature for the given body and timestamp.
 * Uses the Web Crypto API for production-grade HMAC computation.
 * Message format: body + newline + timestamp (matches server LickSigner.cs)
 */
async function computeLickSignature(body: string, timestamp: string, hmacKey: string): Promise<string> {
  const encoder = new TextEncoder()
  const message = `${body}\n${timestamp}`
  
  const keyData = encoder.encode(hmacKey)
  const cryptoKey = await crypto.subtle.importKey(
    'raw',
    keyData,
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  )
  
  const signature = await crypto.subtle.sign(
    'HMAC',
    cryptoKey,
    encoder.encode(message)
  )
  
  // Convert to lowercase hex (matches server LickSigner.cs output)
  return Array.from(new Uint8Array(signature))
    .map(b => b.toString(16).padStart(2, '0'))
    .join('')
}

/**
 * Cached server time offset (in milliseconds) to avoid extra HTTP round-trips.
 * Recalculated every 5 minutes or on first call.
 */
let _serverTimeOffsetMs = 0
let _serverTimeOffsetLastSync = 0
const SERVER_TIME_SYNC_INTERVAL_MS = 5 * 60 * 1000

/**
 * Fetches the current server timestamp for LICK signature synchronization.
 * Caches the offset between local and server time to avoid an extra HTTP
 * round-trip on every security API call. Offset is refreshed every 5 minutes.
 * Falls back to local time if the server is unreachable.
 */
async function getServerTimestamp(apiBaseUrl: string): Promise<string> {
  const now = Date.now()

  if (now - _serverTimeOffsetLastSync < SERVER_TIME_SYNC_INTERVAL_MS && _serverTimeOffsetLastSync > 0) {
    return Math.floor((now + _serverTimeOffsetMs) / 1000).toString()
  }

  try {
    const response = await fetch(`${apiBaseUrl.replace('/api/v1', '')}/health`)
    if (response.ok) {
      const serverDate = response.headers.get('date')
      if (serverDate) {
        const serverTimeMs = new Date(serverDate).getTime()
        _serverTimeOffsetMs = serverTimeMs - now
        _serverTimeOffsetLastSync = now
        return Math.floor(serverTimeMs / 1000).toString()
      }
    }
  } catch {
    // Fall back to local time if server is unreachable
  }
  return Math.floor(now / 1000).toString()
}

/**
 * Retrieves the LICK HMAC key from session storage or environment.
 * In production, the key is fetched from Azure Key Vault via the LICK endpoint.
 * Throws if no key is available to prevent silent authentication bypass with an empty key.
 */
function getLickHmacKey(): string {
  // Check session storage first (set during authentication)
  const storedKey = sessionStorage.getItem('KORE_LICK_HMAC_KEY')
  if (storedKey) return storedKey

  // Check environment variable (set via build configuration)
  const envKey = import.meta.env.VITE_LICK_HMAC_KEY
  if (envKey) return envKey

  // Fail loudly: an empty key produces a valid HMAC that would match a server
  // also configured with an empty key, silently bypassing authentication.
  throw new Error(
    'LICK HMAC key not available. Ensure the auth flow provisions the key via setLickHmacKey() or set VITE_LICK_HMAC_KEY.'
  )
}

/**
 * Generates the complete set of LICK security headers for a security-related API call.
 * Includes all LICK variants, UV modes, OmniVision, and Quantum Handshake headers.
 */
export async function generateLickSecurityHeaders(
  body: string,
  apiBaseUrl: string,
  config: LickSecurityConfig = DEFAULT_SECURITY_CONFIG
): Promise<Record<string, string>> {
  const hmacKey = getLickHmacKey()
  const timestamp = await getServerTimestamp(apiBaseUrl)
  const signature = await computeLickSignature(body, timestamp, hmacKey)
  const traceId = `GADGET-${Date.now()}-${Math.random().toString(36).substring(2, 10)}`

  return {
    'x-lick-sig': signature,
    'x-lick-ts': timestamp,
    'x-lick-variant': config.variant,
    'x-uv-mode': config.uvMode,
    'x-omnivision-enabled': config.omniVisionEnabled ? 'true' : 'false',
    'x-quantum-handshake': config.quantumHandshakeActive ? 'true' : 'false',
    'x-krpt-route': 'gadget-security',
    'x-sentinel-trace': traceId,
    'Content-Type': 'application/json'
  }
}

/**
 * Makes a security-authenticated API call with full LICK + UV + OmniVision + Quantum Handshake headers.
 * This wraps axios-style calls with proper LICK authentication for security endpoints.
 */
export async function securityApiCall<T = unknown>(
  apiBaseUrl: string,
  endpoint: string,
  data: unknown,
  config: LickSecurityConfig = DEFAULT_SECURITY_CONFIG
): Promise<{ data: T; status: number; headers: Record<string, string> }> {
  const body = JSON.stringify(data)
  const headers = await generateLickSecurityHeaders(body, apiBaseUrl, config)

  const response = await fetch(`${apiBaseUrl}/${endpoint}`, {
    method: 'POST',
    headers,
    body,
    credentials: 'include'
  })

  const responseData = await response.json()
  
  if (!response.ok) {
    throw {
      message: responseData.error || `Security API call failed with status ${response.status}`,
      status: response.status,
      data: responseData
    }
  }

  const responseHeaders: Record<string, string> = {}
  response.headers.forEach((value, key) => {
    responseHeaders[key] = value
  })

  return { data: responseData as T, status: response.status, headers: responseHeaders }
}

/**
 * Sets the LICK HMAC key in session storage for subsequent API calls.
 * Called during authentication flow.
 */
export function setLickHmacKey(key: string): void {
  sessionStorage.setItem('KORE_LICK_HMAC_KEY', key)
}

export { LICK_VARIANTS, UV_MODES }
