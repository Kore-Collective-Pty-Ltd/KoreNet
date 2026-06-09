/**
 * KoreNet Graph Subscription Bootstrap
 *
 * Creates the initial Microsoft Graph change-notification subscriptions for
 * monitored Teams channels. Run this once after deploying mcp-graph-server,
 * or whenever channels are added to the monitoring set.
 *
 * Subscriptions created:
 *   - One per monitored channel (channel messages / created)
 *   - One for the ops mailbox inbox (messages / created)
 *
 * All notifications route to the mcp-graph-server webhook endpoint and are
 * republished to `korenet-graph-events` on Service Bus.
 *
 * Usage:
 *   npx ts-node Tools/mcp-graph-server/scripts/bootstrap-subscriptions.ts
 *
 * Environment:
 *   GRAPH_NOTIFICATION_URL      — Webhook endpoint (e.g. https://mcp-graph.korenet.cloud/api/graph/notifications)
 *   GRAPH_CLIENT_STATE_SECRET   — Pre-shared secret echoed back in webhook payloads
 *   TEAMS_TEAM_ID               — Team ID containing monitored channels
 *   OPS_MAILBOX_UPN             — Ops mailbox UPN for mail subscriptions
 *   AZURE_CLIENT_ID             — (optional) for explicit app auth
 *
 * Authentication: DefaultAzureCredential (Workload Identity in-cluster, az login locally)
 */

import { DefaultAzureCredential } from '@azure/identity';
import { Client } from '@microsoft/microsoft-graph-client';
import {
  TokenCredentialAuthenticationProvider,
} from '@microsoft/microsoft-graph-client/authProviders/azureTokenCredentials';

// ---------------------------------------------------------------------------
// Configuration
// ---------------------------------------------------------------------------

const GRAPH_NOTIFICATION_URL = process.env.GRAPH_NOTIFICATION_URL;
const CLIENT_STATE_SECRET = process.env.GRAPH_CLIENT_STATE_SECRET;
const TEAMS_TEAM_ID = process.env.TEAMS_TEAM_ID;
const OPS_MAILBOX_UPN = process.env.OPS_MAILBOX_UPN;

if (!GRAPH_NOTIFICATION_URL) throw new Error('GRAPH_NOTIFICATION_URL is required');
if (!CLIENT_STATE_SECRET) throw new Error('GRAPH_CLIENT_STATE_SECRET is required');
if (!TEAMS_TEAM_ID) throw new Error('TEAMS_TEAM_ID is required');

// Channels to subscribe to (slug → channelId). These are the operational
// channels that agents need real-time awareness of. Subset of the full
// teams-eventbus-channels ConfigMap — only channels where inbound messages
// trigger agent workflows.
const MONITORED_CHANNELS: Record<string, string> = {
  'payment-errors': '19:3f4d315578d3448eb1ccc0c388e6e6d3@thread.tacv2',
  'settlement-errors': '19:b61da577c1aa4fb68178d1358627a4ae@thread.tacv2',
  'compliance-errors': '19:3c3ff36d92164e3d933dc0755a5337b3@thread.tacv2',
  'infrastructure-errors': '19:626d160cc80d496e9acbfe96926ff483@thread.tacv2',
  'vault-errors': '19:f0191f2b24a440ac9cd20704e212e1bb@thread.tacv2',
  'sentinel-alerts': '19:87e55e81eb834e65a13f807270687d7a@thread.tacv2',
  'sovereign-dashboard': '19:21db37a4d9e749bdb86f7e4dc5d1a8d0@thread.tacv2',
  'gbcc-command': '19:d71d4e15578942218e9aa3a43acd90f7@thread.tacv2',
  'korenet-ops': '19:fcd6cdda961c4e0085a1273eafe77a9f@thread.tacv2',
  'bank-escalations': '19:5af2329c078345b08b8bad6451af7b1f@thread.tacv2',
  'github-events': '19:5e8c1824487e4d49b3528dd65ced294a@thread.tacv2',
  'graph-events': '19:048fe45db74b45bcbaf757d10be9b6ce@thread.tacv2',
  'sovereign-genesis': '19:8f155c2256ff4d2b94e8e42853b385a1@thread.tacv2',
  'heartbeat-monitor': '19:7c6bc13aac144f818a9c7a3fbd9a8f5d@thread.tacv2',
};

// Channel message subscription max lifetime = 60 minutes for /teams channels.
// We set slightly under to allow renewal buffer.
const CHANNEL_EXPIRATION_MINUTES = 55;

// Mail subscription max lifetime = 4230 minutes (~2.9 days).
const MAIL_EXPIRATION_MINUTES = 4200;

// ---------------------------------------------------------------------------
// Graph Client Setup
// ---------------------------------------------------------------------------

function createGraphClient(): Client {
  const credential = new DefaultAzureCredential();
  const authProvider = new TokenCredentialAuthenticationProvider(credential, {
    scopes: ['https://graph.microsoft.com/.default'],
  });
  return Client.initWithMiddleware({ authProvider });
}

// ---------------------------------------------------------------------------
// Subscription Helpers
// ---------------------------------------------------------------------------

function expirationFromNow(minutes: number): string {
  const d = new Date(Date.now() + minutes * 60 * 1000);
  return d.toISOString();
}

interface SubscriptionResult {
  slug: string;
  resource: string;
  subscriptionId?: string;
  expirationDateTime?: string;
  error?: string;
}

async function createChannelSubscription(
  client: Client,
  slug: string,
  channelId: string,
): Promise<SubscriptionResult> {
  const resource = `/teams/${TEAMS_TEAM_ID}/channels/${channelId}/messages`;
  try {
    const sub = await client.api('/subscriptions').post({
      changeType: 'created',
      notificationUrl: GRAPH_NOTIFICATION_URL,
      resource,
      expirationDateTime: expirationFromNow(CHANNEL_EXPIRATION_MINUTES),
      clientState: CLIENT_STATE_SECRET,
    });
    return {
      slug,
      resource,
      subscriptionId: sub.id,
      expirationDateTime: sub.expirationDateTime,
    };
  } catch (err: any) {
    return { slug, resource, error: err.message || String(err) };
  }
}

async function createMailSubscription(
  client: Client,
): Promise<SubscriptionResult> {
  if (!OPS_MAILBOX_UPN) {
    return { slug: 'ops-mailbox', resource: 'N/A', error: 'OPS_MAILBOX_UPN not set — skipped' };
  }
  const resource = `/users/${OPS_MAILBOX_UPN}/mailFolders('Inbox')/messages`;
  try {
    const sub = await client.api('/subscriptions').post({
      changeType: 'created',
      notificationUrl: GRAPH_NOTIFICATION_URL,
      resource,
      expirationDateTime: expirationFromNow(MAIL_EXPIRATION_MINUTES),
      clientState: CLIENT_STATE_SECRET,
    });
    return {
      slug: 'ops-mailbox',
      resource,
      subscriptionId: sub.id,
      expirationDateTime: sub.expirationDateTime,
    };
  } catch (err: any) {
    return { slug: 'ops-mailbox', resource, error: err.message || String(err) };
  }
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  console.log('═══════════════════════════════════════════════════════════════');
  console.log(' KoreNet Graph Subscription Bootstrap');
  console.log(' Webhook URL:', GRAPH_NOTIFICATION_URL);
  console.log(' Team ID:', TEAMS_TEAM_ID);
  console.log(' Ops Mailbox:', OPS_MAILBOX_UPN || '(not set)');
  console.log('═══════════════════════════════════════════════════════════════');

  const client = createGraphClient();

  // List existing subscriptions to avoid duplicates
  console.log('\n▶ Checking existing subscriptions...');
  let existingSubs: any[] = [];
  try {
    const resp = await client.api('/subscriptions').get();
    existingSubs = resp.value || [];
    console.log(`  Found ${existingSubs.length} existing subscription(s).`);
  } catch (err: any) {
    console.warn(`  Warning: could not list existing subscriptions: ${err.message}`);
  }

  const existingResources = new Set(existingSubs.map((s: any) => s.resource));

  // Create channel subscriptions
  console.log('\n▶ Creating channel message subscriptions...');
  const results: SubscriptionResult[] = [];

  for (const [slug, channelId] of Object.entries(MONITORED_CHANNELS)) {
    const resource = `/teams/${TEAMS_TEAM_ID}/channels/${channelId}/messages`;
    if (existingResources.has(resource)) {
      console.log(`  ⏭  ${slug} — already subscribed, skipping`);
      results.push({ slug, resource, subscriptionId: 'existing' });
      continue;
    }
    const result = await createChannelSubscription(client, slug, channelId);
    if (result.error) {
      console.error(`  ✗  ${slug} — FAILED: ${result.error}`);
    } else {
      console.log(`  ✓  ${slug} — ${result.subscriptionId} (expires ${result.expirationDateTime})`);
    }
    results.push(result);
  }

  // Create ops mailbox subscription
  console.log('\n▶ Creating ops mailbox subscription...');
  const mailResource = OPS_MAILBOX_UPN
    ? `/users/${OPS_MAILBOX_UPN}/mailFolders('Inbox')/messages`
    : null;
  if (mailResource && existingResources.has(mailResource)) {
    console.log('  ⏭  ops-mailbox — already subscribed, skipping');
    results.push({ slug: 'ops-mailbox', resource: mailResource, subscriptionId: 'existing' });
  } else {
    const mailResult = await createMailSubscription(client);
    if (mailResult.error) {
      console.error(`  ✗  ops-mailbox — ${mailResult.error}`);
    } else {
      console.log(`  ✓  ops-mailbox — ${mailResult.subscriptionId} (expires ${mailResult.expirationDateTime})`);
    }
    results.push(mailResult);
  }

  // Summary
  console.log('\n═══════════════════════════════════════════════════════════════');
  console.log(' BOOTSTRAP SUMMARY');
  console.log('═══════════════════════════════════════════════════════════════');
  const succeeded = results.filter(r => !r.error);
  const failed = results.filter(r => r.error);
  console.log(`  Total:     ${results.length}`);
  console.log(`  Succeeded: ${succeeded.length}`);
  console.log(`  Failed:    ${failed.length}`);
  if (failed.length > 0) {
    console.log('\n  Failed subscriptions:');
    for (const f of failed) {
      console.log(`    - ${f.slug}: ${f.error}`);
    }
  }
  console.log('\n  NOTE: Channel subscriptions expire in ~55 minutes.');
  console.log('  The mcp-graph-server auto-renews via its renewal loop.');
  console.log('  If the server is not running, subscriptions will lapse.');
  console.log('═══════════════════════════════════════════════════════════════');

  if (failed.length > 0) {
    process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error('FATAL:', err);
  process.exitCode = 1;
});
