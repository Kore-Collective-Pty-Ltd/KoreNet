/**
 * KoreNet MCP Work IQ Teams Server — read-only Microsoft Teams integration.
 *
 * Surfaces the fleet's Microsoft Teams observability over Microsoft Graph:
 * joined teams, team detail, channels, channel messages, and members. READ-ONLY
 * — no message send, no membership change (those ride the fleet's gated Graph
 * paths, never this tier). Auth via Entra Workload Identity.
 */

import { z } from 'zod';
import { startWorkIqServer } from './graphCore.js';

const MAX_TOP = 50;

void startWorkIqServer({
  serviceName: 'mcp-workiq-teams-server',
  registerTools: (tool, ctx) => {
    tool(
      'workiq_teams_listTeams',
      'List Microsoft 365 groups that are Teams (id, displayName, description, mail). READ-ONLY.',
      { top: z.number().int().min(1).max(MAX_TOP).default(25), correlationId: z.string().uuid().optional() },
      async ({ top }: { top: number }) => {
        const data = await ctx.graphGet(
          `/groups?$filter=${ctx.enc("resourceProvisioningOptions/Any(x:x eq 'Team')")}` +
            `&$select=id,displayName,description,mail,visibility&$top=${top}`
        );
        return data;
      }
    );

    tool(
      'workiq_teams_getTeam',
      'Get a single team by id. READ-ONLY.',
      { teamId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ teamId }: { teamId: string }) => ctx.graphGet(`/teams/${ctx.assertGraphId('teamId', teamId)}`)
    );

    tool(
      'workiq_teams_listChannels',
      'List channels in a team. READ-ONLY.',
      { teamId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ teamId }: { teamId: string }) => ctx.graphGet(`/teams/${ctx.assertGraphId('teamId', teamId)}/channels`)
    );

    tool(
      'workiq_teams_listChannelMessages',
      'List recent messages in a team channel (newest first). READ-ONLY.',
      {
        teamId: z.string().min(1),
        channelId: z.string().min(1),
        top: z.number().int().min(1).max(MAX_TOP).default(20),
        correlationId: z.string().uuid().optional(),
      },
      async ({ teamId, channelId, top }: { teamId: string; channelId: string; top: number }) =>
        ctx.graphGet(
          `/teams/${ctx.assertGraphId('teamId', teamId)}/channels/${ctx.assertGraphId('channelId', channelId)}/messages?$top=${top}`
        )
    );

    tool(
      'workiq_teams_listMembers',
      'List members of a team. READ-ONLY.',
      { teamId: z.string().min(1), correlationId: z.string().uuid().optional() },
      async ({ teamId }: { teamId: string }) => ctx.graphGet(`/teams/${ctx.assertGraphId('teamId', teamId)}/members`)
    );

    tool(
      'workiq_teams_search',
      'Microsoft Search across Teams chat/channel messages for a query (Copilot grounding surface). READ-ONLY.',
      { query: z.string().min(1), size: z.number().int().min(1).max(MAX_TOP).default(20), correlationId: z.string().uuid().optional() },
      async ({ query, size }: { query: string; size: number }) =>
        ctx.graphSearch([{ entityTypes: ['chatMessage'], query: { queryString: query }, size }])
    );
  },
});
