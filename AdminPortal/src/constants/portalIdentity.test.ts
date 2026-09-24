import { describe, expect, it } from 'vitest';

import { getPortalIdentity } from './portalIdentity';


describe('portal identity', () => {
  it('routes Approvals directly to its authenticated hub', () => {
    expect(getPortalIdentity('approvals.korenet.cloud')).toEqual({
      brand: 'Approvals & Error Command',
      subtitle: 'Governed approval operations',
      defaultAuthenticatedPath: '/dash/approvals',
      directLogin: true,
    });
  });

  it.each(['control.korenet.cloud', 'controlcenter.korenet.cloud'])(
    'identifies %s as the operational Control Center',
    (host) => {
      expect(getPortalIdentity(host)).toEqual({
        brand: 'KoreNet Control Center',
        subtitle: 'Operational command and ecosystem control',
        defaultAuthenticatedPath: '/dashboard',
        directLogin: true,
      });
    },
  );

  it('keeps the canonical Admin Portal defaults for other hosts', () => {
    expect(getPortalIdentity('adminportal.korenet.cloud')).toEqual({
      brand: 'Admin.korenet',
      subtitle: 'Unified Administration Portal',
      defaultAuthenticatedPath: '/dashboard',
      directLogin: false,
    });
  });
});