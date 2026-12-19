import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js';
import { createMcpServer } from './index';

const disabledKeys = [
  'SIGNING_APPROVAL_ENABLED', 'SIGNING_APPROVAL_TENANT_ID', 'SIGNING_APPROVAL_AUDIENCE',
  'SIGNING_APPROVAL_REQUIRED_SCOPE', 'SIGNING_APPROVAL_SOURCE_CHANNEL',
  'SIGNING_APPROVAL_AUTHORITY_REGISTRY_FILE', 'SIGNING_APPROVAL_BINDINGS_FILE',
  'KORENET_AUTHORITY_REGISTRY_SHA256', 'KORENET_APPROVAL_BINDINGS_SHA256',
  'SIGNING_APPROVAL_TEAMS_WEBHOOK_URL',
];

async function withClient<T>(operation: (client: Client) => Promise<T>): Promise<T> {
  const original = new Map(disabledKeys.map(key => [key, process.env[key]]));
  for (const key of disabledKeys) delete process.env[key];
  const [clientTransport, serverTransport] = InMemoryTransport.createLinkedPair();
  const server = createMcpServer();
  const client = new Client({ name: 'approval-tool-test', version: '1.0.0' }, { capabilities: {} });
  try {
    await server.connect(serverTransport);
    await client.connect(clientTransport);
    return await operation(client);
  } finally {
    await client.close().catch(() => undefined);
    await server.close().catch(() => undefined);
    for (const key of disabledKeys) {
      const value = original.get(key);
      if (value === undefined) delete process.env[key]; else process.env[key] = value;
    }
  }
}

test('registers sign_runbookApproval with the complete strict input contract', async () => {
  await withClient(async client => {
    const tools = await client.listTools();
    const tool = tools.tools.find(candidate => candidate.name === 'sign_runbookApproval');
    expect(tool).toBeDefined();
    expect(tool?.description).toContain('never executes');
    expect(tool?.inputSchema.required).toEqual(expect.arrayContaining(['runbookId', 'correlationId', 'parameters', 'parametersSha256']));
    expect(tool?.inputSchema.properties).toMatchObject({
      runbookId: { type: 'string' }, correlationId: { type: 'string' },
      parameters: { type: 'object' }, parametersSha256: { type: 'string' },
      lifetimeSeconds: { type: 'integer', minimum: 1, maximum: 300 },
    });
  });
});

test('disabled capability fails closed through the real MCP tool path', async () => {
  await withClient(async client => {
    const result = await client.callTool({
      name: 'sign_runbookApproval',
      arguments: {
        runbookId: 'RB-TEST-001',
        correlationId: '33333333-3333-4333-8333-333333333333',
        parameters: {},
        parametersSha256: '44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a',
      },
    });
    expect(result.isError).toBe(true);
    const text = Array.isArray(result.content) && result.content[0]?.type === 'text' ? result.content[0].text : '';
    expect(text).toContain('APPROVAL_CAPABILITY_DISABLED');
  });
});
