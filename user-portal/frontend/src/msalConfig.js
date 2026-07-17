export const msalConfig = {
  auth: {
    clientId: process.env.REACT_APP_M365_CLIENT_ID || '',
    authority: `https://login.microsoftonline.com/${process.env.REACT_APP_M365_TENANT_ID || 'c44685be-fd01-4433-a3b6-c46d3e11b82c'}`,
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
