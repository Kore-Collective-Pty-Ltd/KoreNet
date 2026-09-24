KIP-CBS Visibility Sync Solution

This document outlines the architecture, migrations, implementation, workflow, monitoring, runbook, deployment checklist, and security notes for the KIP → CBS visibility synchronization.

## 1. Architecture Changes

### New Visibility Workflow
```mermaid
graph TD
		A[KIP Posts to GL] --> B[Emit destination_credit_posted]
		B --> C[Set internal available_confirmed state]
		C --> D[Begin core_customer_visibility phase]
		D --> E[Call post_customer_hard]
		E --> F{Await hard_posted event?}
		F -- Yes --> G[Request projection update]
		F -- No --> H[Retry/Timeout]
		G --> I{Await projection_updated event?}
		I -- Yes --> J[Clear admin holds]
		I -- No --> H
		J --> K[Emit available_confirmed]
		K --> L[Update public API visibility]
		H --> M[Error escalation]
```

## 2. Database Migrations

```sql
-- Create cbs_posts table for idempotency
CREATE TABLE IF NOT EXISTS cbs_posts (
		idem VARCHAR(255) PRIMARY KEY,
		pid VARCHAR(100) NOT NULL,
		uetr VARCHAR(100) NOT NULL,
		dda VARCHAR(50) NOT NULL,
		amount DECIMAL(15,2) NOT NULL,
		currency CHAR(3) NOT NULL,
		status VARCHAR(20) NOT NULL DEFAULT 'pending',
		attempts INTEGER NOT NULL DEFAULT 0,
		last_try TIMESTAMP WITH TIME ZONE,
		response JSONB,
		created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
		updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Create visibility tracking table
CREATE TABLE IF NOT EXISTS visibility_events (
		event_id SERIAL PRIMARY KEY,
		type VARCHAR(100) NOT NULL,
		payload JSONB NOT NULL,
		pid VARCHAR(100) NOT NULL,
		uetr VARCHAR(100) NOT NULL,
		ts TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_visibility_events_pid_uetr ON visibility_events(pid, uetr);
CREATE INDEX IF NOT EXISTS idx_visibility_events_type ON visibility_events(type);

-- Create dead letter queue for visibility issues
CREATE TABLE IF NOT EXISTS visibility_deadletter (
		id SERIAL PRIMARY KEY,
		pid VARCHAR(100) NOT NULL,
		uetr VARCHAR(100) NOT NULL,
		reason VARCHAR(200) NOT NULL,
		details TEXT,
		created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
		resolved_at TIMESTAMP WITH TIME ZONE,
		resolution VARCHAR(100)
);
```

## 3. Core Implementation Files

### src/post_customer_hard.js
```javascript
const axios = require('axios');
const db = require('./db');
require('dotenv').config();

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function postCustomerHard({ pid, uetr, dda, amount, currency }) {
	const idem = `${pid}:${uetr}:hardpost`;

	const existing = await db.oneOrNone('SELECT * FROM cbs_posts WHERE idem = $1', [idem]);
	if (existing && existing.status === 'success') return { already: true };

	await db.tx(async (t) => {
		await t.none(
			`
			INSERT INTO cbs_posts(idem, pid, uetr, dda, amount, currency, status, attempts, last_try)
			VALUES ($1,$2,$3,$4,$5,$6,'in_progress',0,now())
			ON CONFLICT (idem) DO NOTHING
		`,
			[idem, pid, uetr, dda, amount, currency]
		);
	});

	const base = process.env.CBS_HARD_POST_URL || process.env.CBS_URL || '';
	const url = base.replace(/\/$/, '') + '/v1/hard-post';
	const payload = { dda, amount, currency, reference: uetr, metadata: { pid } };

	for (let attempt = 1; attempt <= 3; attempt++) {
		try {
			const resp = await axios.post(url, payload, {
				headers: {
					'Idempotency-Key': idem,
					Authorization: `Bearer ${process.env.CBS_KEY || ''}`,
				},
				timeout: 10000,
			});

			await db.none('UPDATE cbs_posts SET status=$1, attempts=$2, last_try=now() WHERE idem=$3', [
				'success',
				attempt,
				idem,
			]);

			return { already: false, success: true, resp: resp.data };
		} catch (err) {
			await db.none('UPDATE cbs_posts SET attempts = attempts + 1, last_try=now() WHERE idem=$1', [
				idem,
			]);

			if (attempt < 3) {
				await sleep(500 * attempt);
			} else {
				await db.none('UPDATE cbs_posts SET status=$1 WHERE idem=$2', ['failed', idem]);
				throw new Error('CBS hard post failed after retries: ' + err.message);
			}
		}
	}
}

module.exports = { postCustomerHard };
```

### src/awaitEvent.js (Redis-based event waiter)
```javascript
const { createClient } = require('redis');
require('dotenv').config();

function awaitEvent(eventName, correlation, timeoutMs = 30000) {
	const channel = `waiter:${eventName}:${correlation}`;

	return new Promise(async (resolve, reject) => {
		if (process.env.NO_REDIS === '1') {
			return reject(new Error('Redis disabled (NO_REDIS=1)'));
		}

		const client = createClient({ url: process.env.REDIS_URL });
		client.on('error', (e) => console.error('Redis error', e));
		await client.connect();

		const timer = setTimeout(async () => {
			try {
				await client.quit();
			} catch {}
			reject(new Error('timeout waiting for ' + eventName));
		}, timeoutMs);

		try {
			await client.subscribe(channel, async (message) => {
				clearTimeout(timer);
				try {
					await client.quit();
				} catch {}
				try {
					resolve(JSON.parse(message));
				} catch (e) {
					resolve({ raw: message });
				}
			});
		} catch (e) {
			clearTimeout(timer);
			try {
				await client.quit();
			} catch {}
			reject(e);
		}
	});
}

module.exports = { awaitEvent };
```

### src/resync_visibility.js (CLI tool)
```javascript
#!/usr/bin/env node

require('dotenv').config();
const axios = require('axios');
const minimist = require('minimist');
const db = require('./db');
const { emitEvent } = require('./event-bus');

async function requestProjectionUpdate({ dda, uetr }) {
	const base = process.env.CBS_URL || '';
	const url = base.replace(/\/$/, '') + '/v1/projection/refresh';
	try {
		await axios.post(
			url,
			{ dda, reference: uetr },
			{
				headers: { Authorization: `Bearer ${process.env.CBS_KEY || ''}` },
				timeout: 10000,
			}
		);
		return true;
	} catch (err) {
		console.error('Projection update failed:', err.message);
		return false;
	}
}

async function resync(pid, uetr, dda, amount, currency) {
	const dryRun = process.env.NO_DB === '1';
	console.log(`Starting resync for PID: ${pid}, UETR: ${uetr}${dryRun ? ' (NO_DB mode)' : ''}`);

	if (!dryRun) {
		const alreadyHard = await db.oneOrNone(
			'SELECT * FROM visibility_events WHERE type=$1 AND pid=$2 AND uetr=$3',
			['cbs.customer_posting.hard_posted', pid, uetr]
		);

		if (!alreadyHard) {
			console.log('Hard post missing, executing...');
			const { postCustomerHard } = require('./post_customer_hard');
			await postCustomerHard({ pid, uetr, dda, amount, currency });
		} else {
			console.log('Hard post already completed');
		}

		const proj = await db.oneOrNone(
			'SELECT * FROM visibility_events WHERE type=$1 AND pid=$2 AND uetr=$3',
			['cbs.balance_projection.updated', pid, uetr]
		);

		if (!proj) {
			console.log('Projection update missing, executing...');
			const success = await requestProjectionUpdate({ dda, uetr });
			if (!success) throw new Error('Projection update failed');
		} else {
			console.log('Projection already updated');
		}

		console.log('Clearing administrative holds...');
		const result = await db.result(
			`
			UPDATE account_holds
			SET active=false, cleared_by='resync', cleared_at=now()
			WHERE pid=$1 AND uetr=$2 AND active=true AND regulatory=false
		`,
			[pid, uetr]
		);
		console.log(`Cleared ${result.rowCount || 0} administrative holds`);
	} else {
		console.log('NO_DB=1: Skipping DB checks and hold clearing');
		console.log('Simulating projection refresh...');
		await requestProjectionUpdate({ dda, uetr });
	}

	console.log('Emitting available_confirmed event...');
	await emitEvent('cbs.customer_visible.available_confirmed', {
		pid,
		uetr,
		dda,
		amount,
		currency,
		visible_at: new Date().toISOString(),
	});

	console.log('Resync completed successfully');
}

const args = minimist(process.argv.slice(2));
if (!args.pid || !args.uetr || !args.dda) {
	console.error(
		'Usage: node src/resync_visibility.js --pid=<PID> --uetr=<UETR> --dda=<DDA> [--amount=<AMOUNT>] [--currency=<CURRENCY>]'
	);
	process.exit(1);
}

resync(args.pid, args.uetr, args.dda, args.amount || 0, args.currency || 'USD')
	.then(() => process.exit(0))
	.catch((err) => {
		console.error('Resync failed:', err.message || err);
		process.exit(1);
	});
```

## 4. Workflow Implementation

### State Machine Definition (AWS Step Functions ASL)
```json
{
	"Comment": "KIP-CBS Visibility Workflow",
	"StartAt": "PostCustomerHard",
	"States": {
		"PostCustomerHard": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:postCustomerHard",
			"Next": "WaitForHardPosted",
			"Retry": [
				{
					"ErrorEquals": ["States.TaskFailed"],
					"IntervalSeconds": 5,
					"MaxAttempts": 3,
					"BackoffRate": 2
				}
			]
		},
		"WaitForHardPosted": {
			"Type": "Wait",
			"Seconds": 30,
			"Next": "CheckHardPosted"
		},
		"CheckHardPosted": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:checkEvent",
			"Parameters": {
				"eventType": "cbs.customer_posting.hard_posted",
				"correlation.$": "$.pid + ':' + $.uetr"
			},
			"Next": "RequestProjectionUpdate",
			"Catch": [
				{
					"ErrorEquals": ["EventNotFound"],
					"Next": "HardPostTimeout"
				}
			]
		},
		"RequestProjectionUpdate": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:requestProjectionUpdate",
			"Next": "WaitForProjectionUpdated"
		},
		"WaitForProjectionUpdated": {
			"Type": "Wait",
			"Seconds": 30,
			"Next": "CheckProjectionUpdated"
		},
		"CheckProjectionUpdated": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:checkEvent",
			"Parameters": {
				"eventType": "cbs.balance_projection.updated",
				"correlation.$": "$.pid + ':' + $.uetr"
			},
			"Next": "ClearAdminHolds",
			"Catch": [
				{
					"ErrorEquals": ["EventNotFound"],
					"Next": "ProjectionTimeout"
				}
			]
		},
		"ClearAdminHolds": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:clearAdminHolds",
			"Next": "EmitAvailableConfirmed"
		},
		"EmitAvailableConfirmed": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:emitEvent",
			"Parameters": {
				"type": "cbs.customer_visible.available_confirmed",
				"payload.$": "$"
			},
			"End": true
		},
		"HardPostTimeout": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:handleTimeout",
			"Parameters": {
				"reason": "Hard post timeout",
				"pid.$": "$.pid",
				"uetr.$": "$.uetr"
			},
			"End": true
		},
		"ProjectionTimeout": {
			"Type": "Task",
			"Resource": "arn:aws:lambda:us-east-1:123456789012:function:handleTimeout",
			"Parameters": {
				"reason": "Projection update timeout",
				"pid.$": "$.pid",
				"uetr.$": "$.uetr"
			},
			"End": true
		}
	}
}
```

## 5. Monitoring & Alerting

### Prometheus Metrics
Alert rules (see `prometheus/prometheus.rules.yml`):
```yaml
groups:
- name: kip_visibility
	rules:
	- alert: KIP_Visibility_Timeout
		expr: increase(kip_visibility_timeout_total[5m]) > 0
		for: 1m
		labels:
			severity: page
		annotations:
			summary: "KIP->CBS visibility timeouts detected"
			description: "There are {{ $value }} visibility timeouts in the last 5 minutes. Page operations team."
  
	- alert: KIP_Visibility_Errors
		expr: increase(kip_visibility_errors_total[5m]) > 5
		for: 5m
		labels:
			severity: warning
		annotations:
			summary: "Elevated KIP visibility errors"
			description: "There are {{ $value }} visibility errors in the last 5 minutes. Investigate CBS connectivity."
```

Node metrics (see `src/metrics.js`):
```javascript
const Prometheus = require('prom-client');

const visibilityWaitTime = new Prometheus.Histogram({
	name: 'kip_visibility_wait_time_seconds',
	help: 'Time taken for visibility workflow',
	labelNames: ['status'],
	buckets: [5, 10, 30, 60, 120],
});

const visibilityErrors = new Prometheus.Counter({
	name: 'kip_visibility_errors_total',
	help: 'Total visibility errors by type',
	labelNames: ['type'],
});

const resyncRuns = new Prometheus.Counter({
	name: 'kip_resync_runs_total',
	help: 'Total resync runs by outcome',
	labelNames: ['outcome'],
});

module.exports = { Prometheus, visibilityWaitTime, visibilityErrors, resyncRuns };
```

## 6. Operations Runbook

When customer reports "API shows funds, app doesn't":

1. Gather PID & UETR from customer or logs
2. Check events: `SELECT * FROM visibility_events WHERE pid='<PID>' AND uetr='<UETR>' ORDER BY ts DESC;`
3. Based on missing events:
	 - No hard_posted: `node src/resync_visibility.js --pid=<PID> --uetr=<UETR> --dda=<DDA>`
	 - No projection_updated: Run projection refresh
	 - Administrative holds present: Clear via resync tool
4. If resync fails, check `visibility_deadletter` and page ops

Common commands:
```bash
# One-shot resync (DB-less local check)
$env:NO_DB="1"; node src/resync_visibility.js --pid=123 --uetr=ABC123 --dda=01012345 --amount=500 --currency=USD

# Force projection refresh
curl -XPOST "${CBS_URL}/v1/projection/refresh" \
	-H "Authorization: Bearer $CBS_KEY" \
	-d '{"dda":"01012345","force":true}'

# Check events
psql -c "SELECT type, ts FROM visibility_events WHERE pid='123' AND uetr='ABC123' ORDER BY ts DESC;"
```

## 7. Deployment Checklist

1. [ ] Apply database migrations
2. [ ] Deploy workflow service with new state machine
3. [ ] Deploy idempotent post service
4. [ ] Set up event consumers/webhook relays
5. [ ] Deploy resync tool to operations environment
6. [ ] Configure monitoring and alerts
7. [ ] Test end-to-end in sandbox
8. [ ] Update KIP API to require `available_confirmed` event
9. [ ] Train operations team on new procedures
10. [ ] Deploy to production with canary release

## 8. Security & Compliance Notes

- Never auto-clear regulatory/AML holds (only `regulatory = false`)
- All hold clearances must be logged with operator ID and justification
- Implement dual control for production hold clearances if required
- Ensure all events contain audit trail information
- Regularly audit the `cbs_posts` and `visibility_events` tables

