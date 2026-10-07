/**
 * KoreNet MCP Work IQ SharePoint Server — read-only Microsoft SharePoint
 * integration over Microsoft Graph: site discovery, site detail, document
 * libraries (drives), lists, and content search. READ-ONLY — no site/list/file
 * mutation (those ride the fleet's gated Graph paths). Auth via Entra Workload
 * Identity.
 */

import { z } from 'zod';
import { startWorkIqServer } from './graphCore.js';

const MAX_TOP = 50;

void startWorkIqServer({
  serviceName: 'mcp-workiq-sharepoint-server',
  registerTools: (tool, ctx) => {
    // Accepts a bare Graph site id or the 'host:/sites/name' composite form —
    // the path half is URL-encoded before interpolation.
    const sitePath = (siteId: string): string => {
      const sep = siteId.indexOf(':/');
      if (sep === -1) return ctx.assertGraphId('siteId', siteId);
      const host = ctx.assertGraphId('siteId host', siteId.slice(0, sep));
      const path = siteId.slice(sep + 1); // keep leading '/'
      if (path.includes('..')) throw new Error(`Invalid siteId '${siteId}': no '..' in site path`);
      return `${host}:${encodeURIComponent(path).replace(/%2F/gi, '/')}`;
    };

    tool(
      'workiq_sharepoint_listSites',
      'Search/list SharePoint sites by keyword (blank returns the tenant root set). READ-ONLY.',
      { search: z.string().default(''), correlationId: z.string().uuid().optional() },
      async ({ search }: { search: string }) => ctx.graphGet(`/sites?search=${ctx.enc(search)}`)
    );

    tool(
      'workiq_sharepoint_getSite',
      "Get a SharePoint site by id (or 'host:/sites/name' composite id). READ-ONLY.",
      { siteId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ siteId }: { siteId: string }) => ctx.graphGet(`/sites/${sitePath(siteId)}`)
    );

    tool(
      'workiq_sharepoint_listDrives',
      'List document libraries (drives) in a site. READ-ONLY.',
      { siteId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ siteId }: { siteId: string }) => ctx.graphGet(`/sites/${sitePath(siteId)}/drives`)
    );

    tool(
      'workiq_sharepoint_listLists',
      'List the SharePoint lists in a site. READ-ONLY.',
      { siteId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ siteId }: { siteId: string }) => ctx.graphGet(`/sites/${sitePath(siteId)}/lists`)
    );

    tool(
      'workiq_sharepoint_search',
      'Microsoft Search across SharePoint sites, list items and drive items for a query. READ-ONLY.',
      { query: z.string().min(1), size: z.number().int().min(1).max(MAX_TOP).default(20), correlationId: z.string().uuid().optional() },
      async ({ query, size }: { query: string; size: number }) =>
        // Application-permission search requires an explicit data region.
        ctx.graphSearch([{ entityTypes: ['driveItem', 'listItem', 'site'], query: { queryString: query }, region: process.env.WORKIQ_SEARCH_REGION ?? 'ZAF', size }])
    );
  },
});
