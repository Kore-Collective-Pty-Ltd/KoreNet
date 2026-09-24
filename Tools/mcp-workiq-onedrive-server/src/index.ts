/**
 * KoreNet MCP Work IQ OneDrive Server — read-only Microsoft OneDrive
 * integration over Microsoft Graph: a user's drive, folder children, item
 * detail, in-drive search, and recent items. READ-ONLY — no upload/move/delete
 * (those ride the fleet's gated Graph paths). Auth via Entra Workload Identity.
 */

import { z } from 'zod';
import { startWorkIqServer } from './graphCore.js';

const MAX_TOP = 50;

void startWorkIqServer({
  serviceName: 'mcp-workiq-onedrive-server',
  registerTools: (tool, ctx) => {
    tool(
      'workiq_onedrive_getUserDrive',
      "Get a user's default OneDrive (id, quota, owner). READ-ONLY.",
      { userId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ userId }: { userId: string }) => ctx.graphGet(`/users/${ctx.assertGraphId('userId', userId)}/drive`)
    );

    tool(
      'workiq_onedrive_listChildren',
      "List the children of a drive item (defaults to the drive root). READ-ONLY.",
      {
        driveId: z.string().min(1),
        itemId: z.string().min(1).default('root'),
        top: z.number().int().min(1).max(MAX_TOP).default(50),
        correlationId: z.string().uuid().optional(),
      },
      async ({ driveId, itemId, top }: { driveId: string; itemId: string; top: number }) =>
        ctx.graphGet(
          `/drives/${ctx.assertGraphId('driveId', driveId)}/items/${ctx.assertGraphId('itemId', itemId)}/children?$top=${top}`
        )
    );

    tool(
      'workiq_onedrive_getItem',
      'Get a single drive item by id (metadata only). READ-ONLY.',
      { driveId: z.string().min(1), itemId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ driveId, itemId }: { driveId: string; itemId: string }) =>
        ctx.graphGet(`/drives/${ctx.assertGraphId('driveId', driveId)}/items/${ctx.assertGraphId('itemId', itemId)}`)
    );

    tool(
      'workiq_onedrive_search',
      'Search items within a drive by text. READ-ONLY.',
      { driveId: z.string().min(1), query: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ driveId, query }: { driveId: string; query: string }) => {
        // OData: escape single quotes by doubling, then percent-encode the literal.
        const q = ctx.enc(query.replace(/'/g, "''"));
        return ctx.graphGet(`/drives/${ctx.assertGraphId('driveId', driveId)}/root/search(q='${q}')`);
      }
    );

    tool(
      'workiq_onedrive_recent',
      "List a user's recently used drive items across their OneDrive. READ-ONLY.",
      { userId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ userId }: { userId: string }) => ctx.graphGet(`/users/${ctx.assertGraphId('userId', userId)}/drive/recent`)
    );
  },
});
