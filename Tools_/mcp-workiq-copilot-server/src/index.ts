/**
 * KoreNet MCP Work IQ Copilot Server — read-only Microsoft Copilot integration.
 *
 * Surfaces the Copilot grounding + relevance layer over Microsoft Graph:
 * Microsoft Search (the same retrieval surface Copilot grounds on) and per-user
 * item insights (used / trending / shared). READ-ONLY — no Copilot prompt
 * execution or content mutation (those ride the fleet's gated paths).
 * Auth via Entra Workload Identity.
 */

import { z } from 'zod';
import { startWorkIqServer } from './graphCore.js';

const MAX_SIZE = 50;
const SEARCH_ENTITIES = ['driveItem', 'listItem', 'site', 'message', 'chatMessage', 'event'] as const;

void startWorkIqServer({
  serviceName: 'mcp-workiq-copilot-server',
  registerTools: (tool, ctx) => {
    tool(
      'workiq_copilot_search',
      'Microsoft Search across the tenant (files, mail, chats, events, sites) — the Copilot grounding/retrieval surface. READ-ONLY.',
      {
        query: z.string().min(1),
        entityTypes: z.array(z.enum(SEARCH_ENTITIES)).min(1).default(['driveItem', 'message', 'chatMessage']),
        size: z.number().int().min(1).max(MAX_SIZE).default(20),
        from: z.number().int().min(0).default(0),
        correlationId: z.string().uuid().optional(),
      },
      async ({ query, entityTypes, size, from }: { query: string; entityTypes: string[]; size: number; from: number }) =>
        ctx.graphSearch([{ entityTypes, query: { queryString: query }, from, size }])
    );

    tool(
      'workiq_copilot_usedDocuments',
      'Documents a user recently viewed or modified (Graph insights/used) — Copilot recency signal. READ-ONLY.',
      { userId: z.string().min(1), top: z.number().int().min(1).max(MAX_SIZE).default(20), correlationId: z.string().uuid().optional() },
      async ({ userId, top }: { userId: string; top: number }) =>
        ctx.graphGet(`/users/${ctx.assertGraphId('userId', userId)}/insights/used?$top=${top}`)
    );

    tool(
      'workiq_copilot_trendingDocuments',
      'Documents trending around a user (Graph insights/trending) — Copilot relevance signal. READ-ONLY.',
      { userId: z.string().min(1), top: z.number().int().min(1).max(MAX_SIZE).default(20), correlationId: z.string().uuid().optional() },
      async ({ userId, top }: { userId: string; top: number }) =>
        ctx.graphGet(`/users/${ctx.assertGraphId('userId', userId)}/insights/trending?$top=${top}`)
    );

    tool(
      'workiq_copilot_sharedDocuments',
      'Documents shared with a user (Graph insights/shared) — Copilot collaboration signal. READ-ONLY.',
      { userId: z.string().min(1), top: z.number().int().min(1).max(MAX_SIZE).default(20), correlationId: z.string().uuid().optional() },
      async ({ userId, top }: { userId: string; top: number }) =>
        ctx.graphGet(`/users/${ctx.assertGraphId('userId', userId)}/insights/shared?$top=${top}`)
    );
  },
});
