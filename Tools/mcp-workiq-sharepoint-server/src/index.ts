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
      async ({ siteId }: { siteId: string }) => ctx.graphGet(`/sites/${ctx.assertGraphId('siteId', siteId)}`)
    );

    tool(
      'workiq_sharepoint_listDrives',
      'List document libraries (drives) in a site. READ-ONLY.',
      { siteId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ siteId }: { siteId: string }) => ctx.graphGet(`/sites/${ctx.assertGraphId('siteId', siteId)}/drives`)
    );

    tool(
      'workiq_sharepoint_listLists',
      'List the SharePoint lists in a site. READ-ONLY.',
      { siteId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ siteId }: { siteId: string }) => ctx.graphGet(`/sites/${ctx.assertGraphId('siteId', siteId)}/lists`)
    );

    tool(
      'workiq_sharepoint_search',
      'Microsoft Search across SharePoint sites, list items and drive items for a query. READ-ONLY.',
      { query: z.string().min(1), size: z.number().int().min(1).max(MAX_TOP).default(20), correlationId: z.string().uuid().optional() },
      async ({ query, size }: { query: string; size: number }) =>
        ctx.graphSearch([{ entityTypes: ['driveItem', 'listItem', 'site'], query: { queryString: query }, size }])
    );
  },
});
