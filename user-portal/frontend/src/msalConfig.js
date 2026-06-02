export const msalConfig = {
  auth: {
    clientId: process.env.REACT_APP_M365_CLIENT_ID || '',
    authority: `https://login.microsoftonline.com/${process.env.REACT_APP_M365_TENANT_ID || 'common'}`,
    redirectUri: process.env.REACT_APP_M365_REDIRECT_URI || `${window.location.origin}/auth/callback`,
  },
  cache: {
    cacheLocation: 'localStorage',
    storeAuthStateInCookie: false,
  },
};

export const loginRequest = {
  scopes: ['openid', 'profile', 'email', 'User.Read'],
};
