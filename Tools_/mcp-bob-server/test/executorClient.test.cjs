const { test } = require('node:test');
const assert = require('node:assert/strict');
const { prepareArgoChange } = require('../dist/argoOperations');
const { executeOperations, validateExecution, executorRequestTimeout } = require('../dist/executorClient');
const { promotionRunbookId } = require('../dist/operationsRuntime');
const correlationId = '23841fca-d342-43d6-ad64-efbc0816bfce';
test('B05 readiness rejects whitespace-only bearer files before connecting', async () => {
  await withSyntheticTransport(async ({client,env,keys,fs}) => {
    let connected = false;
    await fs.writeFile(env[keys[3]], ' \r\n\t ');
    const result = await client.operationsReadiness(async () => { connected = true; throw new Error('Must not connect'); });
    assert.equal(connected, false);
    assert.equal(result.ready, false);
    assert.deepEqual(Array.from(result.unusableCredentialFileSettings), ['BOB_EXECUTOR_TOKEN_FILE']);
  });
});
test('readiness distinguishes unset settings from unusable files without exposing paths', async () => {
  const path = require('node:path');
  await withSyntheticTransport(async ({client,env,keys,fs,directory}) => {
    let connected = false;
    await fs.writeFile(path.join(directory, 'empty'), '');
    delete env[keys[0]];
    env[keys[1]] = path.join(directory, 'missing-private-path');
    env[keys[2]] = directory;
    env[keys[3]] = path.join(directory, 'empty');
    const result = await client.operationsReadiness(async () => { connected = true; throw new Error('Must not connect'); });
    assert.equal(result.ready, false);
    assert.equal(result.executionAttempted, false);
    assert.equal(connected, false);
    assert.deepEqual(Array.from(result.missingCredentialFileSettings), keys);
    assert.deepEqual(Array.from(result.unsetCredentialFileSettings), [keys[0]]);
    assert.deepEqual(Array.from(result.unusableCredentialFileSettings), keys.slice(1));
    assert.equal(JSON.stringify(result).includes(directory), false);
  });
});
function request() {
  const proposal = prepareArgoChange({ action: 'SUSPEND', expectedSnapshotSha256: 'a'.repeat(64) }, correlationId);
  return { runbookId: proposal.runbookId, parameters: proposal.parameters, confirmationPhrase: proposal.confirmationPhrase, correlationId,
    approvalEnvelope: { version: 1, algorithm: 'RS256', authorityId: 'test-authority', authorityRole: 'operator', sourceChannel: 'test',
      runbookId: proposal.runbookId, correlationId, parametersSha256: 'b'.repeat(64), nonce: 'testnonce0123456789',
      issuedAt: new Date().toISOString(), expiresAt: new Date(Date.now()+60000).toISOString(), signature: 'test-only-not-a-real-signature' } };
}
test('readiness cleanup failures remain structured and never expose provider details', async () => {
  await withSyntheticTransport(async ({client}) => {
    for (const queryFails of [false, true]) {
      let closed = 0;
      const calls = [];
      const result = await client.operationsReadiness(async () => ({
        call: async name => {
          calls.push(name);
          if (queryFails) throw new Error('private-query-detail');
          return {content:[{type:'text',text:JSON.stringify({runbooks:[request().runbookId,promotionRunbookId]
            .map(runbookId => ({runbookId,executable:true,disabledForExecution:false}))})}]};
        },
        close: async () => { closed++; throw new Error('private-cleanup-detail'); },
      }));
      assert.equal(result.ready, false);
      assert.equal(result.executionAttempted, false);
      assert.equal(result.transportCleanupFailed, true);
      assert.equal(result.reason, 'Executor connection cleanup failed');
      assert.equal(result.result.ready, !queryFails);
      if (queryFails) assert.equal(result.result.reason, 'Authenticated executor registry query failed');
      assert.equal(JSON.stringify(result).includes('private-'), false);
      assert.deepEqual(calls, ['runbooks_listRegistered']);
      assert.equal(closed, 1);
    }
  });
});
test('validates exact scope and approval binding without asserting signature authenticity', () => {
  assert.equal(validateExecution(request()).parameters.action, 'SUSPEND');
  assert.throws(()=>validateExecution({...request(), confirmationPhrase:'yes'}));
  const expired=request(); expired.approvalEnvelope.expiresAt='2020-01-01T00:00:00.000Z';
  assert.throws(()=>validateExecution(expired));
  const arbitrary=request(); arbitrary.parameters.namespace='default';
  assert.throws(()=>validateExecution(arbitrary));
});
test('registered handler receives the original signed request exactly once', async () => {
  const calls=[]; const input=request();
  const connection={call:async(name,args)=>{calls.push({name,args});return name==='runbooks_listRegistered'
    ? {content:[{type:'text',text:JSON.stringify({runbooks:[{runbookId:input.runbookId,executable:true,disabledForExecution:false}]})}]}
    : {content:[{type:'text',text:'execution result'}]};},close:async()=>{}};
  await executeOperations(input,async()=>connection);
  assert.equal(calls.length,2);
  assert.deepEqual(calls[1].args.approvalEnvelope,input.approvalEnvelope);
  assert.deepEqual(calls[1].args.parameters,input.parameters);
});
test('missing handler blocks before submission', async () => {
  const calls=[];
  const result=await executeOperations(request(),async()=>({call:async(name)=>{calls.push(name);return {content:[{type:'text',text:'{"runbooks":[]}'}]};},close:async()=>{}}));
  assert.equal(result.status,'BLOCKED'); assert.deepEqual(calls,['runbooks_listRegistered']);
});
test('ambiguous submission is UNKNOWN and never retried', async () => {
  let submissions=0; const input=request();
  const result=await executeOperations(input,async()=>({call:async(name)=>{
    if(name==='runbooks_listRegistered')return {content:[{type:'text',text:JSON.stringify({runbooks:[{runbookId:input.runbookId,executable:true}]})}]};
    submissions++; throw new Error('transport timeout');
  },close:async()=>{}}));
  assert.equal(result.status,'UNKNOWN'); assert.equal(submissions,1); assert.equal(result.automaticRetry,false);
});
test('release transport budget covers release and recovery without extending discovery waits', () => {
  const parameters = {execute:true,targetRevision:'a'.repeat(40),rollbackRevision:'b'.repeat(40),
    preExistingUnavailableDeployments:[],timeoutSeconds:1200,
    executionIntentObject:{runbookId:promotionRunbookId,requestedAction:'RELEASE_KORENET_UMBRELLA_IMMUTABLE_SHA',movesMoney:false,financialExecution:false,verificationOnly:false}};
  for(const timeoutSeconds of [300,1200,1800]){
    assert.equal(executorRequestTimeout('runbooks_execute',{runbookId:promotionRunbookId,parameters:{...parameters,timeoutSeconds}}),(2*timeoutSeconds+120)*1000);
  }
  assert.equal(executorRequestTimeout('runbooks_listRegistered',{}),30000);
  assert.equal(executorRequestTimeout('runbooks_execute',request()),840000);
  assert.throws(()=>executorRequestTimeout('runbooks_execute',{runbookId:promotionRunbookId,parameters:{...parameters,timeoutSeconds:1801}}));
});

let syntheticCertificate;
async function withSyntheticTransport(check, options = {}) {
  const fs = require('node:fs/promises');
  const path = require('node:path');
  const os = require('node:os');
  const vm = require('node:vm');
  const { createRequire } = require('node:module');
  const keys = ['BOB_EXECUTOR_CLIENT_CERT_FILE','BOB_EXECUTOR_CLIENT_KEY_FILE','BOB_EXECUTOR_CA_FILE','BOB_EXECUTOR_TOKEN_FILE'];
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'bob-transport-'));
  const env = {};
  const observed = { agents: [], connects: [], calls: [], fetches: [], cleanup: [], terminated: 0, closed: 0, destroyed: 0 };
  try {
    const fixture = await (syntheticCertificate ??= withSyntheticCertificate(async fixture => fixture));
    for (const setting of keys) {
      env[setting] = path.join(directory, setting);
      await fs.writeFile(env[setting], setting === keys[3] ? ' \r\nsynthetic.token_~+/-==\t '
        : setting === keys[1] ? fixture.key : fixture.cert);
    }
    const compiled = require.resolve('../dist/executorClient');
    const localRequire = createRequire(compiled);
    const exports = {};
    const registry = { content: [{type:'text',text:JSON.stringify({runbooks:[request().runbookId,promotionRunbookId]
      .map(runbookId => ({runbookId,executable:true,disabledForExecution:false}))})}] };
    const replacements = {
      'node:fs/promises': {
        ...fs,
        access: async (...args) => {
          if (options.accessFails) throw new Error('EACCES private-path');
          return fs.access(...args);
        },
        readFile: async (...args) => {
          if (options.readFails) throw new Error('EACCES private-path');
          return fs.readFile(...args);
        },
        stat: async (...args) => {
          if (options.statFails) throw new Error('EACCES private-path');
          return fs.stat(...args);
        },
      },
      undici: {
        Agent: class {
          constructor(config) { observed.agents.push(config); }
          async destroy() {
            observed.destroyed++;
            observed.cleanup.push('destroy');
            if (options.destroyFails) throw new Error('private-destroy-detail');
            if (options.destroyPromise) await options.destroyPromise;
          }
        },
        fetch: async (url, init) => {
          observed.fetches.push({url:String(url),init});
          if (options.validateTls) require('node:tls').createSecureContext(observed.agents.at(-1).connect);
          if (options.redirect) {
            assert.equal(init.redirect, 'error');
            throw new Error('redirect rejected');
          }
          if (options.receiver) return options.receiver(new Request(url, init));
          return new Response('{}');
        },
      },
      '@modelcontextprotocol/sdk/client/index.js': {
        Client: class {
          async connect(transport, config) {
            observed.connects.push(config);
            await transport.options.fetch(transport.url, {...transport.options.requestInit,redirect:'follow'});
            if (options.connectFails) throw new Error('private-connect-detail');
          }
          async callTool(payload, schema, config) {
            observed.calls.push({payload,config});
            if (payload.name === 'runbooks_listRegistered') return Object.hasOwn(options, 'registry') ? options.registry : registry;
            if (options.submissionFails) throw new Error('private-submission-detail');
            return {content:[{type:'text',text:'synthetic-execution-result'}]};
          }
          async close() {
            observed.closed++;
            observed.cleanup.push('close');
            if (options.closeFails) throw new Error('private-close-detail');
            if (options.closePromise) await options.closePromise;
          }
        },
      },
      '@modelcontextprotocol/sdk/client/streamableHttp.js': {
        StreamableHTTPClientTransport: class {
          constructor(url, transportOptions) { this.url = url; this.options = transportOptions; }
          async terminateSession() {
            observed.terminated++;
            observed.cleanup.push('terminate');
            options.onTerminate?.();
            if (options.terminateFails) throw new Error('private-terminate-detail');
            if (options.terminatePromise) await options.terminatePromise;
          }
        },
      },
    };
    if (options.useInstalledSdk) {
      const { Client } = localRequire('@modelcontextprotocol/sdk/client/index.js');
      const { StreamableHTTPClientTransport } = localRequire('@modelcontextprotocol/sdk/client/streamableHttp.js');
      replacements['@modelcontextprotocol/sdk/client/index.js'] = {
        Client: class extends Client {
          async close() {
            observed.closed++;
            observed.cleanup.push('close');
            return super.close();
          }
        },
      };
      replacements['@modelcontextprotocol/sdk/client/streamableHttp.js'] = {
        StreamableHTTPClientTransport: class extends StreamableHTTPClientTransport {
          async terminateSession() {
            observed.terminated++;
            observed.cleanup.push('terminate');
            return super.terminateSession();
          }
        },
      };
    }
    const wrapper = vm.runInNewContext('(function(require,exports){' + await fs.readFile(compiled, 'utf8') + '\n})', {
      process: {env}, Buffer, URL, AbortSignal, setTimeout: options.setTimeout || setTimeout, clearTimeout: options.clearTimeout || clearTimeout,
    });
    wrapper(name => Object.hasOwn(replacements, name) ? replacements[name] : localRequire(name), exports);
    await check({client:exports,env,keys,directory,fs,observed,fixture});
  } finally {
    await fs.rm(directory, {recursive:true,force:true});
  }
}

test('B01 unset and blank bindings block readiness and the default connection', async () => {
  await withSyntheticTransport(async ({client,env,keys,observed}) => {
    for (const setting of keys) {
      const original = env[setting];
      for (const value of [undefined, ' \t ']) {
        if (value === undefined) delete env[setting]; else env[setting] = value;
        const readiness = await client.operationsReadiness();
        assert.equal(readiness.ready, false);
        assert.equal(readiness.unsetCredentialFileSettings.includes(setting), true);
        await assert.rejects(client.executeOperations(request()), /Required executor credential file setting missing/);
      }
      env[setting] = original;
    }
    assert.equal(observed.agents.length, 0);
  });
});

for (const [label, contents] of [['B02 empty files', ''], ['B05 blank or invalid bearer content', ' \r\n\t ']]) {
  test(`${label} block both readiness and default connection before transport`, async () => {
    await withSyntheticTransport(async ({client,env,keys,fs,observed}) => {
      for (const setting of label.startsWith('B02') ? keys : [keys[3]]) {
        const original = await fs.readFile(env[setting]);
        const values = label.startsWith('B02') ? [contents] : [contents, 'synthetic token', 'synthetic\r\nInjected: header', 'synthetic\0token', 'synthetic\u0100token', 'synthetic=token'];
        for (const value of values) {
          await fs.writeFile(env[setting], value);
          const readiness = await client.operationsReadiness();
          assert.equal(readiness.ready, false);
          assert.equal(readiness.unusableCredentialFileSettings.includes(setting), true);
          await assert.rejects(client.executeOperations(request()), /Unusable executor credential file setting/);
        }
        await fs.writeFile(env[setting], original);
      }
      assert.equal(observed.agents.length, 0);
    });
  });
}

test('B03 directories are never accepted as credential files', async () => {
  await withSyntheticTransport(async ({client,env,keys,directory,observed}) => {
    for (const setting of keys) {
      const original = env[setting];
      env[setting] = directory;
      const readiness = await client.operationsReadiness();
      assert.equal(readiness.unusableCredentialFileSettings.includes(setting), true);
      await assert.rejects(client.executeOperations(request()), /Unusable executor credential file setting/);
      env[setting] = original;
    }
    assert.equal(observed.agents.length, 0);
  });
});

test('B04 access denial and read denial after stat fail closed without leaking paths', async () => {
  for (const options of [{accessFails:true}, {readFails:true}]) {
    await withSyntheticTransport(async ({client,observed}) => {
      const readiness = await client.operationsReadiness();
      assert.equal(readiness.ready, false);
      assert.equal(readiness.unusableCredentialFileSettings.length, 4);
      assert.equal(JSON.stringify(readiness).includes('private-'), false);
      await assert.rejects(client.executeOperations(request()), error => {
        assert.match(error.message, /Unusable executor credential file setting/);
        assert.equal(error.message.includes('private-'), false);
        return true;
      });
      assert.equal(observed.agents.length, 0);
    }, options);
  }
});

test('B05 B06 B07 B09 default transport preserves bearer, strict mTLS, redirect and deadline settings', async () => {
  await withSyntheticTransport(async ({client,observed,fixture}) => {
    const readiness = await client.operationsReadiness();
    assert.equal(readiness.ready, true);
    assert.equal(readiness.pnrPreflightVerified, false);
    assert.equal(readiness.signedApprovalStillRequired, true);
    await client.executeOperations(request());
    for (const agent of observed.agents) {
      assert.equal(agent.connect.minVersion, 'TLSv1.3');
      assert.equal(agent.connect.rejectUnauthorized, true);
      for (const name of ['cert','key','ca']) assert.deepEqual(agent.connect[name], name === 'key' ? fixture.key : fixture.cert);
      assert.equal(agent.headersTimeout, 3720000);
      assert.equal(agent.bodyTimeout, 3720000);
    }
    for (const fetch of observed.fetches) {
      assert.equal(fetch.url, 'https://mcp-runbook-executor.korenet.cloud/mcp');
      assert.equal(fetch.init.redirect, 'error');
      assert.ok(fetch.init.dispatcher);
      assert.equal(fetch.init.headers.Authorization, 'Bearer synthetic.token_~+/-==');
    }
    assert.ok(observed.connects.every(config => config.timeout === 30000));
    assert.deepEqual(observed.calls.map(call => call.config.timeout), [30000,30000,840000]);
    assert.deepEqual(observed.cleanup, ['terminate','close','destroy','terminate','close','destroy']);
    assert.equal(observed.terminated, 2);
    assert.equal(observed.closed, 2);
    assert.equal(observed.destroyed, 2);
  });
});

test('B06 B07 B08 handshake and redirect rejection destroy the agent without submission', async () => {
  for (const options of [{connectFails:true}, {redirect:true}]) {
    await withSyntheticTransport(async ({client,observed}) => {
      const readiness = await client.operationsReadiness();
      assert.equal(readiness.ready, false);
      assert.equal(readiness.executionAttempted, false);
      await assert.rejects(client.executeOperations(request()), /Authenticated executor connection failed/);
      assert.equal(observed.calls.length, 0);
      assert.equal(observed.destroyed, 2);
      assert.equal(observed.fetches.length, 2);
    }, options);
  }
});

test('B08 B10 failed client cleanup still destroys agent and preserves UNKNOWN without retry', async () => {
  await withSyntheticTransport(async ({client,observed}) => {
    const outcome = await client.executeOperations(request());
    assert.equal(outcome.status, 'UNKNOWN');
    assert.equal(outcome.result.status, 'UNKNOWN');
    assert.equal(outcome.result.automaticRetry, false);
    assert.equal(outcome.transportCleanupFailed, true);
    assert.equal(outcome.automaticRetry, false);
    assert.equal(JSON.stringify(outcome).includes('private-'), false);
    assert.deepEqual(observed.calls.map(call => call.payload.name), ['runbooks_listRegistered','runbooks_execute']);
    assert.equal(observed.closed, 1);
    assert.equal(observed.destroyed, 1);
  }, {submissionFails:true,closeFails:true});
});

test('cleanup rejection preserves successful MCP results and never retries submission', async () => {
  for (const options of [{terminateFails:true}, {closeFails:true}, {destroyFails:true},
    {terminateFails:true,closeFails:true,destroyFails:true}]) {
    await withSyntheticTransport(async ({client,observed}) => {
      const outcome = await client.executeOperations(request());
      assert.equal(outcome.content[0].text, 'synthetic-execution-result');
      assert.equal(outcome.result.content, outcome.content);
      assert.equal(outcome.transportCleanupFailed, true);
      assert.equal(outcome.automaticRetry, false);
      assert.equal(JSON.stringify(outcome).includes('private-'), false);
      assert.deepEqual(observed.calls.map(call => call.payload.name), ['runbooks_listRegistered','runbooks_execute']);
      assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
      assert.equal(observed.closed, 1);
      assert.equal(observed.destroyed, 1);
    }, options);
  }
});

test('termination rejection keeps readiness, BLOCKED and UNKNOWN outcomes redacted without retries', async () => {
  for (const mode of ['readiness','blocked','unknown']) {
    await withSyntheticTransport(async ({client,observed}) => {
      const outcome = mode === 'readiness' ? await client.operationsReadiness() : await client.executeOperations(request());
      assert.equal(outcome.transportCleanupFailed, true);
      assert.equal(JSON.stringify(outcome).includes('private-'), false);
      if (mode === 'readiness') {
        assert.equal(outcome.ready, false);
        assert.equal(outcome.result.ready, true);
        assert.equal(outcome.executionAttempted, false);
      } else {
        assert.equal(outcome.status, mode === 'blocked' ? 'BLOCKED' : 'UNKNOWN');
        assert.equal(outcome.result.status, outcome.status);
        assert.equal(outcome.automaticRetry, false);
      }
      assert.deepEqual(observed.calls.map(call => call.payload.name), mode === 'unknown'
        ? ['runbooks_listRegistered','runbooks_execute'] : ['runbooks_listRegistered']);
      assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
    }, {terminateFails:true,submissionFails:mode === 'unknown',
      ...(mode === 'blocked' ? {registry:{content:[]}} : {})});
  }
});

test('all stalled cleanup phases attempt close at 30s and destroy at 60s with a 90s total limit', async () => {
  for (const mode of ['readiness','success','blocked','unknown']) {
    const timers = new Map();
    const rejections = [];
    let now = 0;
    let onTerminate;
    const terminationStarted = new Promise(resolve => { onTerminate = resolve; });
    const stalled = () => new Promise((_, reject) => { rejections.push(reject); });
    const options = {
      onTerminate,
      terminatePromise:stalled(),closePromise:stalled(),destroyPromise:stalled(),
      submissionFails:mode === 'unknown',
      ...(mode === 'blocked' ? {registry:{content:[]}} : {}),
      setTimeout: (callback, milliseconds) => {
        assert.ok([30000,90000].includes(milliseconds));
        const timer = {callback,deadline:now+milliseconds};
        timers.set(timer, timer);
        return timer;
      },
      clearTimeout: timer => timers.delete(timer),
    };
    const advance = async milliseconds => {
      now += milliseconds;
      for (const timer of [...timers.values()]) {
        if (timer.deadline <= now && timers.delete(timer)) timer.callback();
      }
      await new Promise(resolve => setImmediate(resolve));
    };
    await withSyntheticTransport(async ({client,observed}) => {
      const pending = mode === 'readiness' ? client.operationsReadiness() : client.executeOperations(request());
      await terminationStarted;
      assert.deepEqual(observed.cleanup, ['terminate']);
      await advance(30000);
      assert.deepEqual(observed.cleanup, ['terminate','close']);
      await advance(30000);
      assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
      await advance(30000);
      const outcome = await pending;
      assert.equal(outcome.transportCleanupFailed, true);
      if (mode === 'readiness') {
        assert.equal(outcome.ready, false);
        assert.equal(outcome.result.ready, true);
        assert.equal(outcome.executionAttempted, false);
      } else {
        assert.equal(outcome.automaticRetry, false);
        if (mode === 'success') assert.equal(outcome.content[0].text, 'synthetic-execution-result');
        else {
          assert.equal(outcome.status, mode === 'blocked' ? 'BLOCKED' : 'UNKNOWN');
          assert.equal(outcome.result.status, outcome.status);
        }
      }
      for (const reject of rejections) reject(new Error('private-late-cleanup-rejection'));
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(timers.size, 0);
      assert.equal(JSON.stringify(outcome).includes('private-'), false);
      assert.deepEqual(observed.calls.map(call => call.payload.name), ['success','unknown'].includes(mode)
        ? ['runbooks_listRegistered','runbooks_execute'] : ['runbooks_listRegistered']);
      assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
    }, options);
  }
});

test('installed SDK terminates synthetic receiver sessions before closing without resubmission', async () => {
  for (const mode of ['readiness','success','unknown','delete-failure','stateless','unsupported-delete']) {
    const sessions = new Set();
    const requests = [];
    let deleted = 0;
    let responseBodyCancelled = 0;
    const receiver = async httpRequest => {
      const sessionId = httpRequest.headers.get('mcp-session-id');
      assert.equal(httpRequest.headers.get('authorization'), 'Bearer synthetic.token_~+/-==');
      if (httpRequest.method === 'GET') return new Response(null, {status:405});
      if (httpRequest.method === 'DELETE') {
        assert.equal(sessions.has(sessionId), true);
        deleted++;
        if (mode === 'delete-failure') return new Response('synthetic-delete-failure', {status:500});
        if (mode === 'unsupported-delete') return new Response(null, {status:405});
        sessions.delete(sessionId);
        return new Response(new ReadableStream({cancel() { responseBodyCancelled++; }}));
      }
      assert.equal(httpRequest.method, 'POST');
      const message = await httpRequest.json();
      requests.push(message);
      if (message.method === 'initialize') {
        const headers = {'content-type':'application/json'};
        if (mode !== 'stateless') {
          sessions.add('synthetic-session');
          headers['mcp-session-id'] = 'synthetic-session';
        }
        return new Response(JSON.stringify({jsonrpc:'2.0',id:message.id,result:{
          protocolVersion:message.params.protocolVersion,capabilities:{tools:{}},
          serverInfo:{name:'synthetic-offline-receiver',version:'1.0.0'},
        }}), {headers});
      }
      if (mode !== 'stateless') assert.equal(sessions.has(sessionId), true);
      if (message.method === 'notifications/initialized') return new Response(null, {status:202});
      assert.equal(message.method, 'tools/call');
      if (message.params.name === 'runbooks_execute' && mode === 'unknown') throw new Error('synthetic-response-lost');
      const result = message.params.name === 'runbooks_listRegistered'
        ? {content:[{type:'text',text:JSON.stringify({runbooks:[request().runbookId,promotionRunbookId]
          .map(runbookId => ({runbookId,executable:true}))})}]}
        : {content:[{type:'text',text:'synthetic-execution-result'}]};
      return new Response(JSON.stringify({jsonrpc:'2.0',id:message.id,result}), {headers:{'content-type':'application/json'}});
    };
    await withSyntheticTransport(async ({client,observed}) => {
      const outcome = mode === 'readiness' ? await client.operationsReadiness() : await client.executeOperations(request());
      if (mode === 'readiness') assert.equal(outcome.ready, true);
      else if (mode === 'unknown') {
        assert.equal(outcome.status, 'UNKNOWN');
        assert.equal(outcome.automaticRetry, false);
      } else assert.equal(outcome.content[0].text, 'synthetic-execution-result');
      assert.equal(outcome.transportCleanupFailed, mode === 'delete-failure' ? true : undefined);
      assert.equal(deleted, mode === 'stateless' ? 0 : 1);
      assert.equal(sessions.size, ['delete-failure','unsupported-delete'].includes(mode) ? 1 : 0);
      assert.equal(responseBodyCancelled, ['readiness','success','unknown'].includes(mode) ? 1 : 0);
      assert.deepEqual(requests.filter(message => message.method === 'tools/call').map(message => message.params.name),
        mode === 'readiness' ? ['runbooks_listRegistered'] : ['runbooks_listRegistered','runbooks_execute']);
      assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
    }, {useInstalledSdk:true,receiver});
  }
});

test('stalled client close attempts destroy after its 30s phase within the 90s cleanup bound', async () => {
  for (const submissionFails of [false, true]) {
    const timers = new Map();
    let rejectClose;
    let destroyTimerScheduled;
    const destroying = new Promise(resolve => { destroyTimerScheduled = resolve; });
    let closeTimerScheduled;
    const closing = new Promise(resolve => { closeTimerScheduled = resolve; });
    let phase = 0;
    const options = {
      submissionFails,
      closePromise: new Promise((_, reject) => { rejectClose = reject; }),
      destroyPromise: new Promise(() => {}),
      setTimeout: (callback, milliseconds) => {
        const timer = {callback,milliseconds};
        timers.set(timer, timer);
        if (milliseconds === 30000) {
          if (phase++ === 1) closeTimerScheduled(timer); else if (phase === 3) destroyTimerScheduled(timer);
        } else assert.equal(milliseconds, 90000);
        return timer;
      },
      clearTimeout: timer => timers.delete(timer),
    };
    await withSyntheticTransport(async ({client,observed}) => {
      const pending = client.executeOperations(request());
      const closeTimer = await closing;
      assert.equal(observed.destroyed, 0);
      closeTimer.callback();
      const destroyTimer = await destroying;
      assert.equal(observed.destroyed, 1);
      const deadline = [...timers.values()].find(timer => timer.milliseconds === 90000);
      deadline.callback();
      const outcome = await pending;
      assert.equal(outcome.transportCleanupFailed, true);
      assert.equal(outcome.automaticRetry, false);
      if (submissionFails) {
        assert.equal(outcome.status, 'UNKNOWN');
        assert.equal(outcome.result.status, 'UNKNOWN');
      } else assert.equal(outcome.content[0].text, 'synthetic-execution-result');
      rejectClose(new Error('private-late-close-rejection'));
      destroyTimer.callback();
      await new Promise(resolve => setImmediate(resolve));
      assert.equal(timers.size, 0);
      assert.equal(observed.closed, 1);
      assert.equal(observed.destroyed, 1);
      assert.deepEqual(observed.calls.map(call => call.payload.name), ['runbooks_listRegistered','runbooks_execute']);
    }, options);
  }
});

test('failed connection keeps its redacted original error when any cleanup phase rejects', async () => {
  for (const options of [{terminateFails:true}, {closeFails:true}, {destroyFails:true},
    {terminateFails:true,closeFails:true,destroyFails:true}]) {
    await withSyntheticTransport(async ({client,observed}) => {
      await assert.rejects(client.executeOperations(request()), {message:'Authenticated executor connection failed'});
      assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
      assert.equal(observed.connects.length, 1);
      assert.equal(observed.calls.length, 0);
    }, {connectFails:true,...options});
  }
});

test('failed initialization cleanup is bounded to 30s phases and 90s overall without masking or retries', async () => {
  const timers = new Map();
  const rejections = [];
  let now = 0;
  let onTerminate;
  const terminationStarted = new Promise(resolve => { onTerminate = resolve; });
  const stalled = () => new Promise((_, reject) => { rejections.push(reject); });
  const advance = async () => {
    now += 30000;
    for (const timer of [...timers.values()]) {
      if (timer.deadline <= now && timers.delete(timer)) timer.callback();
    }
    await new Promise(resolve => setImmediate(resolve));
  };
  await withSyntheticTransport(async ({client,observed}) => {
    const pending = assert.rejects(client.executeOperations(request()), {message:'Authenticated executor connection failed'});
    await terminationStarted;
    assert.deepEqual(observed.cleanup, ['terminate']);
    await advance();
    assert.deepEqual(observed.cleanup, ['terminate','close']);
    await advance();
    assert.deepEqual(observed.cleanup, ['terminate','close','destroy']);
    await advance();
    await pending;
    for (const reject of rejections) reject(new Error('private-late-cleanup-rejection'));
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(timers.size, 0);
    assert.equal(observed.connects.length, 1);
    assert.equal(observed.calls.length, 0);
  }, {
    connectFails:true,onTerminate,terminatePromise:stalled(),closePromise:stalled(),destroyPromise:stalled(),
    setTimeout: (callback, milliseconds) => {
      assert.ok([30000,90000].includes(milliseconds));
      const timer = {callback,deadline:now+milliseconds};
      timers.set(timer, timer);
      return timer;
    },
    clearTimeout: timer => timers.delete(timer),
  });
});

test('installed SDK cleans allocated sessions after initialization failure despite its aborted transport', async () => {
  for (const mode of ['invalid-protocol','initialized-failure','stateless','delete-failure','unsupported-delete']) {
    const methods = [];
    const sessions = new Set();
    let initializeSignal;
    const receiver = async httpRequest => {
      if (httpRequest.method === 'GET') return new Response(null, {status:405});
      if (httpRequest.method === 'DELETE') {
        methods.push('DELETE');
        assert.equal(initializeSignal.aborted, true);
        assert.equal(httpRequest.signal.aborted, false);
        assert.equal(httpRequest.headers.get('mcp-session-id'), 'synthetic-failed-session');
        assert.equal(httpRequest.headers.get('authorization'), 'Bearer synthetic.token_~+/-==');
        if (mode === 'delete-failure') return new Response('private-delete-detail', {status:500});
        if (mode === 'unsupported-delete') return new Response(null, {status:405});
        sessions.delete('synthetic-failed-session');
        return new Response(null, {status:204});
      }
      assert.equal(httpRequest.method, 'POST');
      const message = await httpRequest.json();
      methods.push(message.method);
      if (message.method === 'initialize') {
        initializeSignal = httpRequest.signal;
        const headers = {'content-type':'application/json'};
        if (mode !== 'stateless') {
          sessions.add('synthetic-failed-session');
          headers['mcp-session-id'] = 'synthetic-failed-session';
        }
        return new Response(JSON.stringify({jsonrpc:'2.0',id:message.id,result:{
          protocolVersion:mode === 'initialized-failure' ? message.params.protocolVersion : 'unsupported-private-version',
          capabilities:{tools:{}},serverInfo:{name:'synthetic-offline-receiver',version:'1.0.0'},
        }}), {headers});
      }
      assert.equal(message.method, 'notifications/initialized');
      return new Response('private-initialized-failure', {status:500});
    };
    await withSyntheticTransport(async ({client,observed}) => {
      await assert.rejects(client.executeOperations(request()), {message:'Authenticated executor connection failed'});
      assert.deepEqual(methods, ['initialize', ...(mode === 'initialized-failure' ? ['notifications/initialized'] : []),
        ...(mode === 'stateless' ? [] : ['DELETE'])]);
      assert.deepEqual(observed.cleanup, ['close','terminate','close','destroy']);
      assert.equal(sessions.size, ['delete-failure','unsupported-delete'].includes(mode) ? 1 : 0);
    }, {useInstalledSdk:true,receiver});
  }
});

test('cleanup keeps status, MCP error flags and exact original responses accessible', async () => {
  for (const response of [Object.freeze({status:'SUCCESS',isError:false}),
    Object.freeze({status:'REJECTED',isError:true}), 'synthetic-result', null]) {
    const input = request();
    let submissions = 0;
    const outcome = await executeOperations(input, async () => ({
      call: async name => {
        if (name === 'runbooks_listRegistered') return {content:[{type:'text',text:JSON.stringify({runbooks:[{runbookId:input.runbookId,executable:true}]})}]};
        submissions++;
        return response;
      },
      close: () => { throw new Error('private-synchronous-cleanup-error'); },
    }));
    assert.equal(outcome.result, response);
    if (response && typeof response === 'object') {
      assert.equal(outcome.status, response.status);
      assert.equal(outcome.isError, response.isError);
    }
    assert.equal(outcome.transportCleanupFailed, true);
    assert.equal(outcome.automaticRetry, false);
    assert.equal(submissions, 1);
  }
});

test('stalled injected cleanup preserves BLOCKED and readiness query results at the deadline', async () => {
  for (const readiness of [false, true]) {
    let scheduled;
    const timerScheduled = new Promise(resolve => { scheduled = resolve; });
    let cleared = 0;
    await withSyntheticTransport(async ({client}) => {
      let calls = 0;
      let closed = 0;
      const connection = {
        call: async () => { calls++; return {content:[{type:'text',text:'{"runbooks":[]}'}]}; },
        close: () => { closed++; return new Promise(() => {}); },
      };
      const pending = readiness ? client.operationsReadiness(async () => connection)
        : client.executeOperations(request(), async () => connection);
      const timer = await timerScheduled;
      assert.equal(timer.milliseconds, 90000);
      timer.callback();
      const outcome = await pending;
      assert.equal(outcome.transportCleanupFailed, true);
      if (readiness) {
        assert.equal(outcome.ready, false);
        assert.equal(outcome.result.ready, false);
        assert.equal(outcome.result.runbooks.length, 2);
        assert.equal(outcome.executionAttempted, false);
      } else {
        assert.equal(outcome.status, 'BLOCKED');
        assert.equal(outcome.result.status, 'BLOCKED');
        assert.equal(outcome.automaticRetry, false);
      }
      assert.equal(calls, 1);
      assert.equal(closed, 1);
      assert.equal(cleared, 1);
    }, {
      setTimeout: (callback, milliseconds) => { const timer = {callback,milliseconds}; scheduled(timer); return timer; },
      clearTimeout: () => { cleared++; },
    });
  }
});

test('E09 readiness and execution both reject conflicting registry text blocks', async () => {
  const registry = {content:[
    {type:'text',text:JSON.stringify({runbooks:[request().runbookId,promotionRunbookId]
      .map(runbookId => ({runbookId,executable:true}))})},
    {type:'text',text:JSON.stringify({runbooks:[{runbookId:request().runbookId,executable:true,disabledForExecution:true}]})},
  ]};
  await withSyntheticTransport(async ({client,observed}) => {
    const readiness = await client.operationsReadiness();
    assert.equal(readiness.ready, false);
    assert.equal(readiness.executionAttempted, false);
    const outcome = await client.executeOperations(request());
    assert.equal(outcome.status, 'BLOCKED');
    assert.equal(outcome.automaticRetry, false);
    assert.deepEqual(observed.calls.map(call => call.payload.name), ['runbooks_listRegistered','runbooks_listRegistered']);
    assert.equal(observed.closed, 2);
    assert.equal(observed.destroyed, 2);
  }, {registry});
});

async function withSyntheticCertificate(check) {
  const fs = require('node:fs/promises');
  const path = require('node:path');
  const os = require('node:os');
  const { execFileSync } = require('node:child_process');
  const bundled = path.join(process.env.ProgramFiles || 'C:/Program Files', 'Git/usr/bin/openssl.exe');
  const openssl = require('node:fs').existsSync(bundled) ? bundled : 'openssl';
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'bob-synthetic-pem-'));
  try {
    const key = path.join(directory, 'key.pem');
    const csr = path.join(directory, 'request.pem');
    const cert = path.join(directory, 'cert.pem');
    const expired = path.join(directory, 'expired.pem');
    const issuerKey = path.join(directory, 'issuer-key.pem');
    const issuerCert = path.join(directory, 'issuer-cert.pem');
    const leaf = path.join(directory, 'leaf.pem');
    const options = {stdio:'pipe',env:{OPENSSL_CONF:os.devNull}};
    execFileSync(openssl, ['req','-new','-newkey','rsa:2048','-nodes','-subj','/CN=bob-synthetic-only','-keyout',key,'-out',csr], options);
    execFileSync(openssl, ['x509','-req','-in',csr,'-signkey',key,'-days','1','-out',cert], options);
    execFileSync(openssl, ['x509','-req','-in',csr,'-signkey',key,'-days','0','-out',expired], options);
    execFileSync(openssl, ['req','-x509','-newkey','rsa:2048','-nodes','-subj','/CN=bob-synthetic-issuer',
      '-keyout',issuerKey,'-out',issuerCert,'-days','1'], options);
    execFileSync(openssl, ['x509','-req','-in',csr,'-CA',issuerCert,'-CAkey',issuerKey,
      '-set_serial','2','-days','1','-out',leaf], options);
    return await check({key:await fs.readFile(key),cert:await fs.readFile(cert),expired:await fs.readFile(expired),
      leaf:await fs.readFile(leaf),issuer:await fs.readFile(issuerCert)});
  } finally {
    await fs.rm(directory, {recursive:true,force:true});
  }
}

test('E01-E05 offline PEM checks distinguish parsing from authentication and validity', async context => {
  await withSyntheticCertificate(async fixture => {
    const { createSecureContext } = require('node:tls');
    const { generateKeyPairSync, X509Certificate } = require('node:crypto');
    const base = {cert:fixture.cert,key:fixture.key,ca:fixture.cert,minVersion:'TLSv1.3',rejectUnauthorized:true};
    assert.doesNotThrow(() => createSecureContext(base));
    const mismatch = generateKeyPairSync('rsa', {modulusLength:2048}).privateKey.export({type:'pkcs8',format:'pem'});
    for (const [name, field, material] of [
      ['E01 malformed certificate', 'cert', '-----BEGIN CERTIFICATE-----\ninvalid\n-----END CERTIFICATE-----'],
      ['E02 malformed private key', 'key', '-----BEGIN PRIVATE KEY-----\ninvalid\n-----END PRIVATE KEY-----'],
      ['E04 certificate and private key mismatch', 'key', mismatch],
    ]) {
      await context.test(`${name} fails local TLS parsing and remains redacted`, async () => {
        assert.throws(() => createSecureContext({...base,[field]:material}));
        await withSyntheticTransport(async ({client,env,keys,fs,observed}) => {
          await fs.writeFile(env[keys[0]], field === 'cert' ? material : fixture.cert);
          await fs.writeFile(env[keys[1]], field === 'key' ? material : fixture.key);
          await fs.writeFile(env[keys[2]], fixture.cert);
          const readiness = await client.operationsReadiness();
          assert.equal(readiness.ready, false);
          assert.equal(readiness.reason, 'Executor client certificate/key parsing or matching failed');
          await assert.rejects(client.executeOperations(request()), {message:'Executor client certificate/key parsing or matching failed'});
          assert.equal(observed.calls.length, 0);
          assert.equal(observed.agents.length, 0);
          assert.equal(observed.destroyed, 0);
        }, {validateTls:true});
      });
    }
    await context.test('E03 malformed CA parsing alone does not verify peer trust', () => {
      const ca = '-----BEGIN CERTIFICATE-----\ninvalid\n-----END CERTIFICATE-----';
      assert.throws(() => new X509Certificate(ca));
      assert.doesNotThrow(() => createSecureContext({...base,ca}));
    });
    await context.test('E05 expired certificate is parser-loadable; mock readiness is not validity proof', async () => {
      assert.ok(Date.parse(new X509Certificate(fixture.expired).validTo) < Date.now());
      assert.doesNotThrow(() => createSecureContext({...base,cert:fixture.expired}));
      await withSyntheticTransport(async ({client,env,keys,fs}) => {
        await fs.writeFile(env[keys[0]], fixture.expired);
        await fs.writeFile(env[keys[1]], fixture.key);
        await fs.writeFile(env[keys[2]], fixture.cert);
        const readiness = await client.operationsReadiness();
        assert.equal(readiness.ready, true);
        assert.equal(readiness.executionAttempted, false);
        assert.equal(readiness.pnrPreflightVerified, false);
        assert.equal(readiness.signedApprovalStillRequired, true);
      }, {validateTls:true});
    });
  });
});

test('certificate/key preflight rejects malformed, mismatched and encrypted keys before connecting', async () => {
  await withSyntheticCertificate(async fixture => {
    const mismatch = require('node:crypto').generateKeyPairSync('rsa', {modulusLength:2048})
      .privateKey.export({type:'pkcs8',format:'pem'});
    const encrypted = require('node:crypto').createPrivateKey(fixture.key)
      .export({type:'pkcs8',format:'pem',cipher:'aes-256-cbc',passphrase:'synthetic-test-only'});
    for (const material of [
      {cert:'-----BEGIN CERTIFICATE-----\ninvalid\n-----END CERTIFICATE-----',key:fixture.key},
      {cert:fixture.cert,key:'-----BEGIN PRIVATE KEY-----\ninvalid\n-----END PRIVATE KEY-----'},
      {cert:fixture.cert,key:mismatch},
      {cert:fixture.cert,key:encrypted},
    ]) {
      await withSyntheticTransport(async ({client,env,keys,fs,observed}) => {
        await fs.writeFile(env[keys[0]], material.cert);
        await fs.writeFile(env[keys[1]], material.key);
        let connected = false;
        const readiness = await client.operationsReadiness(async () => {
          connected = true;
          throw new Error('Must not connect');
        });
        assert.equal(connected, false);
        assert.equal(readiness.ready, false);
        assert.equal(readiness.executionAttempted, false);
        assert.equal(readiness.reason, 'Executor client certificate/key parsing or matching failed');
        await assert.rejects(client.executeOperations(request()), {
          message:'Executor client certificate/key parsing or matching failed',
        });
        assert.equal(observed.agents.length, 0);
        assert.equal(observed.fetches.length, 0);
      });
    }
  });
});

test('leaf-first chain is accepted by pair validation and preserved intact for TLS', async () => {
  await withSyntheticTransport(async ({client,env,keys,fs,observed,fixture}) => {
    const { X509Certificate, createPrivateKey } = require('node:crypto');
    const chain = Buffer.concat([fixture.leaf,fixture.issuer]);
    const privateKey = createPrivateKey(fixture.key);
    assert.equal(new X509Certificate(fixture.leaf).verify(new X509Certificate(fixture.issuer).publicKey), true);
    assert.equal(new X509Certificate(chain).checkPrivateKey(privateKey), true);
    assert.equal(new X509Certificate(fixture.issuer).checkPrivateKey(privateKey), false);
    await fs.writeFile(env[keys[0]], chain);
    await fs.writeFile(env[keys[2]], fixture.issuer);
    const readiness = await client.operationsReadiness();
    assert.equal(readiness.ready, true);
    assert.equal(readiness.executionAttempted, false);
    const outcome = await client.executeOperations(request());
    assert.equal(outcome.content[0].text, 'synthetic-execution-result');
    assert.ok(observed.agents.every(agent => agent.connect.cert.equals(chain)));
    await fs.writeFile(env[keys[0]], Buffer.concat([fixture.issuer,fixture.leaf]));
    const reversed = await client.operationsReadiness();
    assert.equal(reversed.ready, false);
    assert.equal(reversed.reason, 'Executor client certificate/key parsing or matching failed');
    await assert.rejects(client.executeOperations(request()), {message:'Executor client certificate/key parsing or matching failed'});
    assert.equal(observed.agents.length, 2);
  }, {validateTls:true});
});

test('E06 syntactically valid bearer does not imply successful authentication', async () => {
  await withSyntheticTransport(async ({client,observed}) => {
    const readiness = await client.operationsReadiness();
    assert.equal(readiness.ready, false);
    assert.equal(readiness.executionAttempted, false);
    assert.equal(observed.fetches[0].init.headers.Authorization, 'Bearer synthetic.token_~+/-==');
    assert.equal(observed.calls.length, 0);
    assert.equal(observed.destroyed, 1);
  }, {connectFails:true});
});

test('E07 access, stat and read errors expose setting names but no provider details', async () => {
  for (const options of [{accessFails:true},{statFails:true},{readFails:true}]) {
    await withSyntheticTransport(async ({client,keys,directory,observed}) => {
      const readiness = await client.operationsReadiness();
      assert.deepEqual(Array.from(readiness.unusableCredentialFileSettings), keys);
      assert.equal(readiness.ready, false);
      assert.equal(JSON.stringify(readiness).includes(directory), false);
      assert.equal(JSON.stringify(readiness).includes('private-path'), false);
      await assert.rejects(client.executeOperations(request()), error => {
        assert.ok(keys.some(setting => error.message === `Unusable executor credential file setting: ${setting}`));
        return true;
      });
      assert.equal(observed.agents.length, 0);
    }, options);
  }
});

test('E08 installed SDK closes transport on initialization failure and Bob destroys its agent', async () => {
  const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
  const sdkClient = new Client({name:'synthetic-offline-client',version:'1.0.0'});
  let closed = 0;
  const transport = {
    start:async () => {},
    send:async () => { throw new Error('synthetic-initialization-failure'); },
    close:async () => { closed++; transport.onclose?.(); },
  };
  await assert.rejects(sdkClient.connect(transport), /synthetic-initialization-failure/);
  assert.equal(closed, 1);
  assert.equal(sdkClient.transport, undefined);
  await withSyntheticTransport(async ({client,observed}) => {
    await assert.rejects(client.executeOperations(request()), {message:'Authenticated executor connection failed'});
    assert.equal(observed.connects.length, 1);
    assert.equal(observed.destroyed, 1);
    assert.equal(observed.calls.length, 0);
  }, {connectFails:true});
});

test('E09 malformed registry responses block readiness and submission without retry', async () => {
  const enabled = {type:'text',text:JSON.stringify({runbooks:[request().runbookId,promotionRunbookId]
    .map(runbookId => ({runbookId,executable:true}))})};
  for (const registry of [null, {}, {content:[]}, {isError:true,content:[enabled]},
    {content:[enabled,{type:'text',text:'private-malformed-json'}]},
    {content:[enabled,{type:'text',text:'{"runbooks":null}'}]},
    {content:[enabled,{type:'text',text:JSON.stringify({runbooks:[{runbookId:request().runbookId,executable:'true'}]})}]},
  ]) {
    await withSyntheticTransport(async ({client,observed}) => {
      const readiness = await client.operationsReadiness();
      assert.equal(readiness.ready, false);
      const outcome = await client.executeOperations(request());
      assert.equal(outcome.status, 'BLOCKED');
      assert.equal(outcome.automaticRetry, false);
      assert.equal(JSON.stringify([readiness,outcome]).includes('private-'), false);
      assert.deepEqual(observed.calls.map(call => call.payload.name), ['runbooks_listRegistered','runbooks_listRegistered']);
      assert.equal(observed.closed, 2);
      assert.equal(observed.destroyed, 2);
    }, {registry});
  }
});

test('E10 unknown execution outcome is returned without retry after successful cleanup', async () => {
  await withSyntheticTransport(async ({client,observed}) => {
    const outcome = await client.executeOperations(request());
    assert.equal(outcome.status, 'UNKNOWN');
    assert.equal(outcome.automaticRetry, false);
    assert.equal(outcome.correlationId, correlationId);
    assert.equal(JSON.stringify(outcome).includes('private-'), false);
    assert.deepEqual(observed.calls.map(call => call.payload.name), ['runbooks_listRegistered','runbooks_execute']);
    assert.equal(observed.closed, 1);
    assert.equal(observed.destroyed, 1);
  }, {submissionFails:true});
});