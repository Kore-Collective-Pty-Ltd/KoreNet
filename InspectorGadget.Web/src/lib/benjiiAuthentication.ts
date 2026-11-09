import { BrowserCacheLocation, InteractionRequiredAuthError, PublicClientApplication } from '@azure/msal-browser'

let client: Promise<PublicClientApplication> | undefined

function authenticationSettings() {
  const tenantId = import.meta.env.VITE_BENJII_TENANT_ID
  const clientId = import.meta.env.VITE_BENJII_CLIENT_ID
  const scope = import.meta.env.VITE_BENJII_USER_SCOPE
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
  if (!tenantId || !clientId || !uuid.test(tenantId) || !uuid.test(clientId) || !scope) {
    throw new Error('Benjii sign-in is not configured for this environment.')
  }
  return { tenantId, clientId, scope }
}

async function authenticationClient() {
  const settings = authenticationSettings()
  if (!client) {
    const instance = new PublicClientApplication({
      auth: { clientId: settings.clientId, authority: `https://login.microsoftonline.com/${settings.tenantId}`,
        redirectUri: window.location.origin },
      cache: { cacheLocation: BrowserCacheLocation.MemoryStorage }
    })
    client = instance.initialize().then(() => instance).catch(() => {
      client = undefined
      throw new Error('Benjii sign-in initialization failed.')
    })
  }
  return { instance: await client, scope: settings.scope }
}

export async function signInToBenjii(): Promise<void> {
  const { instance, scope } = await authenticationClient()
  try {
    const result = await instance.loginPopup({ scopes: [scope], prompt: 'select_account' })
    if (!result.account) throw new Error('No account')
    instance.setActiveAccount(result.account)
  } catch {
    throw new Error('Benjii sign-in failed or was cancelled.')
  }
}

export async function benjiiUserHeaders(): Promise<Record<string, string>> {
  const { instance, scope } = await authenticationClient()
  const account = instance.getActiveAccount()
  if (!account) throw new Error('Sign in to Benjii Prime before requesting integration data.')
  try {
    const result = await instance.acquireTokenSilent({ account, scopes: [scope] })
    if (!result.accessToken) throw new Error('No access token')
    return { Authorization: `Bearer ${result.accessToken}`, 'x-correlation-id': crypto.randomUUID() }
  } catch (failure) {
    throw new Error(failure instanceof InteractionRequiredAuthError
      ? 'Your session requires sign-in again.' : 'Unable to acquire Benjii integration authorization.')
  }
}