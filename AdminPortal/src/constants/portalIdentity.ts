export interface PortalIdentity {
  brand: string;
  subtitle: string;
  defaultAuthenticatedPath: string;
  directLogin: boolean;
}

const DEFAULT_IDENTITY: PortalIdentity = {
  brand: 'Admin.korenet',
  subtitle: 'Unified Administration Portal',
  defaultAuthenticatedPath: '/dashboard',
  directLogin: false,
};

export function getPortalIdentity(hostname = window.location.hostname): PortalIdentity {
  const host = hostname.toLowerCase();

  if (host === 'approvals.korenet.cloud') {
    return {
      brand: 'Approvals & Error Command',
      subtitle: 'Governed approval operations',
      defaultAuthenticatedPath: '/dash/approvals',
      directLogin: true,
    };
  }

  if (host === 'superadmin.korenet.cloud') {
    return {
      brand: 'KoreNet Super Admin',
      subtitle: 'Platform administration',
      defaultAuthenticatedPath: '/dashboard',
      directLogin: true,
    };
  }

  if (host === 'control.korenet.cloud' || host === 'controlcenter.korenet.cloud') {
    return {
      brand: 'KoreNet Control Center',
      subtitle: 'Operational command and ecosystem control',
      defaultAuthenticatedPath: '/dashboard',
      directLogin: true,
    };
  }

  return DEFAULT_IDENTITY;
}