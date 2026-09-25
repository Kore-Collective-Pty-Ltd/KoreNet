import { DatabaseSync } from 'node:sqlite';
import { createCipheriv, createDecipheriv, createHmac, randomBytes, randomUUID } from 'node:crypto';
import { authorizeCase, caseStates, holdCase, KycError, requireEditable, requireRole } from './domain.mjs';

export class Store {
  constructor(path, key, retentionDays) {
    if (!Buffer.isBuffer(key) || key.length !== 32) throw new Error('encryption_key_required');
    if (!Number.isInteger(retentionDays) || retentionDays < 1 || retentionDays > 3650) throw new Error('retention_policy_required');
    this.key = key;
    this.retentionDays = retentionDays;
    this.transactionDepth = 0;
    this.db = new DatabaseSync(path);
    this.db.exec(`PRAGMA journal_mode=WAL; PRAGMA secure_delete=ON; PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, tenant TEXT NOT NULL, owner TEXT NOT NULL,
        revision INTEGER NOT NULL, expires TEXT NOT NULL, payload BLOB NOT NULL);
      CREATE INDEX IF NOT EXISTS case_owner ON cases(tenant, owner);
      CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, case_id TEXT NOT NULL, payload BLOB NOT NULL);
      CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, case_id TEXT, payload BLOB NOT NULL,
        delivered INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS requests (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
        expires TEXT NOT NULL, payload BLOB NOT NULL);
      CREATE TABLE IF NOT EXISTS verification_sessions (id TEXT PRIMARY KEY, case_id TEXT NOT NULL,
        binding_hash TEXT NOT NULL, expires TEXT NOT NULL, payload BLOB NOT NULL,
        UNIQUE(case_id, binding_hash));`);
    this.transaction(() => {
      const columns = this.db.prepare('PRAGMA table_info(cases)').all().map(column => column.name);
      if (!columns.includes('sequence')) this.db.exec('ALTER TABLE cases ADD COLUMN sequence INTEGER');
      if (!columns.includes('status')) this.db.exec('ALTER TABLE cases ADD COLUMN status TEXT');
      if (!columns.includes('legal_hold')) this.db.exec('ALTER TABLE cases ADD COLUMN legal_hold INTEGER NOT NULL DEFAULT 0');
      for (const row of this.db.prepare('SELECT rowid, id, payload FROM cases WHERE sequence IS NULL OR status IS NULL').all()) {
        const record = JSON.parse(this.open(row.payload, row.id).toString());
        this.db.prepare('UPDATE cases SET sequence = ?, status = ?, legal_hold = ? WHERE id = ?')
          .run(row.rowid, this.hash(record.status), record.legalHold?.active ? 1 : 0, row.id);
      }
      this.db.exec(`CREATE TABLE IF NOT EXISTS case_sequence (id INTEGER PRIMARY KEY CHECK(id = 1), value INTEGER NOT NULL);
        INSERT OR IGNORE INTO case_sequence(id, value) SELECT 1, COALESCE(MAX(sequence), 0) FROM cases;
        CREATE UNIQUE INDEX IF NOT EXISTS case_sequence_unique ON cases(sequence);
        CREATE INDEX IF NOT EXISTS case_page_owner ON cases(tenant, owner, sequence DESC);
        CREATE INDEX IF NOT EXISTS case_page_review ON cases(tenant, sequence DESC);
        CREATE INDEX IF NOT EXISTS case_page_owner_status ON cases(tenant, owner, status, sequence DESC);
        CREATE INDEX IF NOT EXISTS case_page_review_status ON cases(tenant, status, sequence DESC);
        CREATE INDEX IF NOT EXISTS case_retention ON cases(legal_hold, expires);`);
      const requestColumns = this.db.prepare('PRAGMA table_info(requests)').all().map(column => column.name);
      if (!requestColumns.includes('case_id')) {
        this.db.exec('ALTER TABLE requests ADD COLUMN case_id TEXT');
        for (const row of this.db.prepare('SELECT id, payload FROM requests').all()) {
          const result = JSON.parse(this.open(row.payload, row.id).toString());
          this.db.prepare('UPDATE requests SET case_id = ?, payload = ? WHERE id = ?')
            .run(result.id, this.seal(Buffer.from(JSON.stringify({ id: result.id, revision: result.revision })), row.id), row.id);
        }
      }
      this.db.exec('CREATE INDEX IF NOT EXISTS request_case ON requests(case_id)');
      // Payload migration: the identity number became a required profile field
      // (idNumber). Cases persisted before the requirement are pushed back to
      // draft so the applicant re-edits against the current schema — the field
      // is never fabricated. Decided or closed cases are untouched.
      for (const row of this.db.prepare('SELECT id, payload FROM cases').all()) {
        const record = JSON.parse(this.open(row.payload, row.id).toString());
        if (record.deleted || ['approved', 'rejected', 'withdrawn'].includes(record.status)) continue;
        const idNumber = record.profile?.idNumber;
        if (typeof idNumber === 'string' && idNumber.trim()) continue;
        const migrated = { ...record, status: 'draft', revision: record.revision + 1,
          updatedAt: new Date().toISOString() };
        this.db.prepare('UPDATE cases SET payload = ?, revision = ?, status = ? WHERE id = ?')
          .run(this.seal(Buffer.from(JSON.stringify(migrated)), row.id), migrated.revision,
            this.hash('draft'), row.id);
        this.audit('kyc.migration.field_required', null, randomUUID(), row.id);
      }
    });
  }

  hash(value) {
    return createHmac('sha256', this.key).update(value).digest('hex');
  }

  seal(value, context) {
    const nonce = randomBytes(12);
    const cipher = createCipheriv('aes-256-gcm', this.key, nonce);
    cipher.setAAD(Buffer.from(context));
    const encrypted = Buffer.concat([cipher.update(value), cipher.final()]);
    return Buffer.concat([nonce, cipher.getAuthTag(), encrypted]);
  }

  open(value, context) {
    const bytes = Buffer.from(value);
    const cipher = createDecipheriv('aes-256-gcm', this.key, bytes.subarray(0, 12));
    cipher.setAAD(Buffer.from(context));
    cipher.setAuthTag(bytes.subarray(12, 28));
    return Buffer.concat([cipher.update(bytes.subarray(28)), cipher.final()]);
  }

  transaction(action) {
    const depth = this.transactionDepth++;
    const savepoint = `kyc_transaction_${depth}`;
    try {
      this.db.exec(depth ? `SAVEPOINT ${savepoint}` : 'BEGIN IMMEDIATE');
    } catch (error) {
      this.transactionDepth--;
      throw error;
    }
    try {
      const result = action();
      if (result && typeof result.then === 'function') throw new Error('synchronous_transaction_required');
      this.db.exec(depth ? `RELEASE SAVEPOINT ${savepoint}` : 'COMMIT');
      return result;
    } catch (error) {
      this.db.exec(depth ? `ROLLBACK TO SAVEPOINT ${savepoint}` : 'ROLLBACK');
      if (depth) this.db.exec(`RELEASE SAVEPOINT ${savepoint}`);
      throw error;
    } finally {
      this.transactionDepth--;
    }
  }

  get(id) {
    const row = this.db.prepare('SELECT payload, expires FROM cases WHERE id = ?').get(id);
    if (!row || row.expires <= new Date().toISOString()) throw new KycError(404, 'case_not_found');
    return JSON.parse(this.open(row.payload, id).toString());
  }

  list(actor, review = false) {
    if (review) requireRole(actor, 'Kyc.Reviewer');
    const tenant = this.hash(actor.tenantId);
    const now = new Date().toISOString();
    const rows = review
      ? this.db.prepare('SELECT id FROM cases WHERE tenant = ? AND expires > ? ORDER BY rowid DESC LIMIT 100').all(tenant, now)
      : this.db.prepare('SELECT id FROM cases WHERE tenant = ? AND owner = ? AND expires > ? ORDER BY rowid DESC LIMIT 100')
        .all(tenant, this.hash(actor.subject), now);
    return rows.map(row => this.get(row.id));
  }

  listPage(actor, { review = false, limit = 25, cursor, status } = {}) {
    if (review) requireRole(actor, 'Kyc.Reviewer');
    if (typeof review !== 'boolean' || !Number.isInteger(limit) || limit < 1 || limit > 100 ||
        (status !== undefined && !caseStates.includes(status))) throw new KycError(422, 'invalid_request');
    const tenant = this.hash(actor.tenantId);
    const owner = this.hash(actor.subject);
    const context = `case-page:${this.hash(JSON.stringify([actor.tenantId, actor.subject, review, status ?? null]))}`;
    let high = this.db.prepare('SELECT value FROM case_sequence WHERE id = 1').get().value;
    let before = null;
    if (cursor !== undefined) {
      try {
        if (typeof cursor !== 'string' || cursor.length > 2048 || !/^[A-Za-z0-9_-]+$/.test(cursor)) throw new Error('cursor');
        const bytes = Buffer.from(cursor, 'base64url');
        if (bytes.toString('base64url') !== cursor) throw new Error('cursor');
        const decoded = JSON.parse(this.open(bytes, context).toString());
        if (decoded.version !== 1 || !Number.isSafeInteger(decoded.high) || !Number.isSafeInteger(decoded.before) ||
            decoded.high < 1 || decoded.before < 1 || decoded.before > decoded.high ||
            !Number.isSafeInteger(decoded.expires) || decoded.expires <= Date.now()) throw new Error('cursor');
        high = decoded.high;
        before = decoded.before;
      } catch { throw new KycError(422, 'invalid_cursor'); }
    }
    const bounds = [new Date().toISOString(), high, before ?? high + 1, limit + 1];
    const rows = review
      ? status === undefined
        ? this.db.prepare('SELECT id, sequence FROM cases WHERE tenant = ? AND expires > ? AND sequence <= ? AND sequence < ? ORDER BY sequence DESC LIMIT ?')
          .all(tenant, ...bounds)
        : this.db.prepare('SELECT id, sequence FROM cases WHERE tenant = ? AND status = ? AND expires > ? AND sequence <= ? AND sequence < ? ORDER BY sequence DESC LIMIT ?')
          .all(tenant, this.hash(status), ...bounds)
      : status === undefined
        ? this.db.prepare('SELECT id, sequence FROM cases WHERE tenant = ? AND owner = ? AND expires > ? AND sequence <= ? AND sequence < ? ORDER BY sequence DESC LIMIT ?')
          .all(tenant, owner, ...bounds)
        : this.db.prepare('SELECT id, sequence FROM cases WHERE tenant = ? AND owner = ? AND status = ? AND expires > ? AND sequence <= ? AND sequence < ? ORDER BY sequence DESC LIMIT ?')
          .all(tenant, owner, this.hash(status), ...bounds);
    const selected = rows.slice(0, limit);
    const nextCursor = rows.length > limit ? this.seal(Buffer.from(JSON.stringify({ version: 1, high,
      before: selected.at(-1).sequence, expires: Date.now() + 3600000 })), context).toString('base64url') : null;
    return { items: selected.map(row => this.get(row.id)), nextCursor };
  }

  save(record, eventType, actor, correlationId, expectedRevision) {
    return this.transaction(() => {
    const existing = this.db.prepare('SELECT revision, expires, tenant, owner, payload FROM cases WHERE id = ?').get(record.id);
    if (existing && existing.expires <= new Date().toISOString()) throw new KycError(404, 'case_not_found');
    if (existing && existing.revision !== expectedRevision) throw new KycError(409, 'revision_conflict');
    if (!existing && expectedRevision !== undefined) throw new KycError(404, 'case_not_found');
    if (!caseStates.includes(record.status)) throw new KycError(422, 'invalid_case_status');
    if (existing) {
      const previous = JSON.parse(this.open(existing.payload, record.id).toString());
      if (existing.tenant !== this.hash(record.tenantId) || existing.owner !== this.hash(record.ownerId) ||
          previous.createdAt !== record.createdAt || JSON.stringify(previous.legalHold) !== JSON.stringify(record.legalHold)) {
        throw new KycError(409, 'immutable_case_fields');
      }
    } else if (record.legalHold !== undefined) throw new KycError(409, 'immutable_case_fields');
    const expires = existing?.expires ?? new Date(Date.now() + this.retentionDays * 86400000).toISOString();
    const updated = { ...record, revision: existing ? existing.revision + 1 : 1,
      updatedAt: new Date().toISOString(), expiresAt: expires };
    const sequence = existing ? this.db.prepare('SELECT sequence FROM cases WHERE id = ?').get(record.id).sequence
      : this.db.prepare('UPDATE case_sequence SET value = value + 1 WHERE id = 1 RETURNING value').get().value;
    this.db.prepare(`INSERT INTO cases(id, tenant, owner, revision, expires, payload, sequence, status) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
      ON CONFLICT(id) DO UPDATE SET revision = excluded.revision, payload = excluded.payload, status = excluded.status`)
      .run(updated.id, this.hash(updated.tenantId), this.hash(updated.ownerId), updated.revision, expires,
        this.seal(Buffer.from(JSON.stringify(updated)), updated.id), sequence, this.hash(updated.status));
    this.audit(eventType, actor, correlationId, updated.id);
    return updated;
    });
  }

  holdTarget(id) {
    const row = this.db.prepare('SELECT payload, expires, legal_hold FROM cases WHERE id = ?').get(id);
    if (!row || (row.expires <= new Date().toISOString() && !row.legal_hold)) throw new KycError(404, 'case_not_found');
    const record = JSON.parse(this.open(row.payload, id).toString());
    return { id: record.id, tenantId: record.tenantId, ownerId: record.ownerId, revision: record.revision,
      legalHold: { active: Boolean(record.legalHold?.active), updatedAt: record.legalHold?.updatedAt ?? null } };
  }

  setLegalHold(id, actor, active, reason, correlationId, expectedRevision) {
    return this.transaction(() => {
      requireRole(actor, 'Kyc.Reviewer');
      const target = this.holdTarget(id);
      authorizeCase(target, actor);
      if (target.revision !== expectedRevision) throw new KycError(409, 'revision_conflict');
      const row = this.db.prepare('SELECT payload FROM cases WHERE id = ?').get(id);
      const updated = holdCase(JSON.parse(this.open(row.payload, id).toString()), actor, active, reason);
      updated.revision++;
      updated.updatedAt = updated.legalHold.updatedAt;
      this.db.prepare('UPDATE cases SET payload = ?, revision = ?, legal_hold = ? WHERE id = ?')
        .run(this.seal(Buffer.from(JSON.stringify(updated)), id), updated.revision, active ? 1 : 0, id);
      this.audit(active ? 'kyc.legal_hold.applied' : 'kyc.legal_hold.released', actor, correlationId, id);
      return { id, revision: updated.revision, legalHold: { active, updatedAt: updated.updatedAt } };
    });
  }

  deleteCase(id, actor, correlationId, expectedRevision) {
    return this.transaction(() => {
      requireRole(actor, 'Kyc.Applicant');
      const record = this.get(id);
      authorizeCase(record, actor, true);
      requireEditable(record);
      if (record.revision !== expectedRevision) throw new KycError(409, 'revision_conflict');
      this.db.prepare('DELETE FROM evidence WHERE case_id = ?').run(id);
      this.db.prepare('DELETE FROM verification_sessions WHERE case_id = ?').run(id);
      this.db.prepare('DELETE FROM cases WHERE id = ?').run(id);
      this.audit('kyc.case.deleted', actor, correlationId, id);
      return { id, revision: record.revision + 1, deleted: true };
    });
  }

  audit(eventType, actor, correlationId, caseId = null, code = null, verification = null, extra = null) {
    const id = randomUUID();
    const event = { id, eventType, correlationId, causationId: correlationId,
      timestampUtc: new Date().toISOString(), timestamp: new Date().toISOString(),
      source: 'korekyc', severity: code ? 'MEDIUM' : 'LOW', caseId,
      tenantRef: actor ? this.hash(actor.tenantId) : null,
      tenantId: actor?.tenantId || null,
      actorRef: actor ? this.hash(actor.subject) : null, code,
      ...(verification ? { sessionId: verification.sessionId, bindingHash: verification.bindingHash,
        causationId: verification.causationId } : {}),
      ...(extra?.decision ? { decision: extra.decision } : {}),
      topic: extra?.topic || (code === 'unauthorized' ? 'korenet-vault-errors'
        : code?.startsWith('verification_') ? 'korenet-compliance-errors'
        : code ? 'korenet-infrastructure-errors' : 'korenet-kyc-events') };
    this.db.prepare('INSERT INTO events(id, case_id, payload) VALUES(?, ?, ?)')
      .run(id, caseId, this.seal(Buffer.from(JSON.stringify(event)), id));
    return event;
  }

  // Decided cases are republished on the dedicated decisions topic carrying a
  // privacy-minimal register payload (no documents, no raw evidence bytes) so
  // downstream consumers — the KoreBank pre-spend register listener — can act
  // on the outcome without calling back into this API.
  emitDecision(record, actor, correlationId) {
    return this.audit(`kyc.register.${record.status}`, actor, correlationId, record.id, null, null, {
      topic: 'korenet-kyc-decisions',
      decision: {
        caseId: record.id, status: record.status, revision: record.revision,
        ownerId: record.ownerId, ownerUpn: record.ownerUpn ?? null, tenantId: record.tenantId,
        documentType: record.profile?.documentType ?? null,
        country: record.profile?.country ?? null,
        evidenceKinds: (record.evidence || []).map(item => item.kind),
        biometric: { status: record.biometric?.status ?? 'not_verified', provider: record.biometric?.provider ?? null },
        decision: record.decision ? { outcome: record.decision.outcome, reviewedAt: record.decision.reviewedAt,
          scope: record.decision.scope } : null,
        updatedAt: record.updatedAt,
      },
    });
  }

  putEvidence(caseId, id, bytes) {
    this.db.prepare('INSERT INTO evidence(id, case_id, payload) VALUES(?, ?, ?)')
      .run(id, caseId, this.seal(bytes, `${caseId}:${id}`));
  }

  saveVerificationSession(checkpoint) {
    return this.transaction(() => {
      const { sessionId, expiresAt, ...binding } = checkpoint.binding;
      const record = this.get(binding.caseId);
      if (record.tenantId !== binding.tenantId || record.status !== 'submitted' || record.legalHold?.active ||
          JSON.stringify(record.biometric.binding) !== JSON.stringify(binding)) throw new KycError(409, 'verification_binding_changed');
      const existing = this.db.prepare('SELECT payload FROM verification_sessions WHERE id = ?').get(sessionId);
      if (existing) {
        const previous = JSON.parse(this.open(existing.payload, `verification:${sessionId}`).toString());
        if (JSON.stringify(previous.binding) !== JSON.stringify(checkpoint.binding) || previous.provider !== checkpoint.provider ||
            previous.endpoint !== checkpoint.endpoint || (previous.providerReference !== null && previous.providerReference !== checkpoint.providerReference)) {
          throw new KycError(409, 'verification_checkpoint_changed');
        }
      }
      this.db.prepare(`INSERT INTO verification_sessions(id, case_id, binding_hash, expires, payload) VALUES(?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET payload = excluded.payload`)
        .run(sessionId, binding.caseId, this.hash(JSON.stringify(binding)), expiresAt,
          this.seal(Buffer.from(JSON.stringify(checkpoint)), `verification:${sessionId}`));
    });
  }

  loadVerificationSession(sessionId) {
    const row = this.db.prepare('SELECT payload, case_id FROM verification_sessions WHERE id = ?').get(sessionId);
    if (!row) return null;
    const record = this.get(row.case_id);
    const checkpoint = JSON.parse(this.open(row.payload, `verification:${sessionId}`).toString());
    const { sessionId: storedId, expiresAt, ...binding } = checkpoint.binding;
    if (storedId !== sessionId || record.tenantId !== binding.tenantId || record.status !== 'submitted' ||
        record.legalHold?.active || JSON.stringify(record.biometric.binding) !== JSON.stringify(binding)) return null;
    return checkpoint;
  }

  findVerificationSession(caseId, binding) {
    const row = this.db.prepare('SELECT id FROM verification_sessions WHERE case_id = ? AND binding_hash = ?')
      .get(caseId, this.hash(JSON.stringify(binding)));
    return row ? this.loadVerificationSession(row.id) : null;
  }

  getEvidence(caseId, id) {
    this.get(caseId);
    const row = this.db.prepare('SELECT payload FROM evidence WHERE case_id = ? AND id = ?').get(caseId, id);
    if (!row) throw new KycError(404, 'evidence_not_found');
    return this.open(row.payload, `${caseId}:${id}`);
  }

  removeEvidence(caseId, id) {
    this.db.prepare('DELETE FROM evidence WHERE case_id = ? AND id = ?').run(caseId, id);
  }

  history(caseId) {
    return this.db.prepare('SELECT id, payload FROM events WHERE case_id = ? ORDER BY rowid').all(caseId)
      .map(row => JSON.parse(this.open(row.payload, row.id).toString()));
  }

  pending() {
    return this.db.prepare('SELECT id, payload FROM events WHERE delivered = 0 ORDER BY rowid LIMIT 50').all()
      .map(row => JSON.parse(this.open(row.payload, row.id).toString()));
  }

  outboxStatus() {
    const { pending } = this.db.prepare('SELECT COUNT(*) AS pending FROM events WHERE delivered = 0').get();
    const row = this.db.prepare('SELECT id, payload FROM events WHERE delivered = 0 ORDER BY rowid LIMIT 1').get();
    return { pending, oldestPendingAt: row ? JSON.parse(this.open(row.payload, row.id).toString()).timestamp : null };
  }

  acknowledge(id) {
    this.db.prepare('UPDATE events SET delivered = 1 WHERE id = ?').run(id);
  }

  idempotent(actor, key, operation, fingerprint, action, replay = saved => this.get(saved.id)) {
    const id = this.hash(`${actor.tenantId}:${actor.subject}:${operation}:${key}`);
    return this.transaction(() => {
      const row = this.db.prepare('SELECT fingerprint, expires, payload FROM requests WHERE id = ?').get(id);
      if (row) {
        if (row.fingerprint !== fingerprint) throw new KycError(409, 'idempotency_conflict');
        if (row.expires <= new Date().toISOString()) throw new KycError(409, 'idempotency_expired');
        const saved = JSON.parse(this.open(row.payload, id).toString());
        if (saved.deleted === true) {
          if (this.db.prepare('SELECT id FROM cases WHERE id = ?').get(saved.id)) throw new KycError(409, 'idempotency_stale');
          return saved;
        }
        const current = replay(saved);
        if (current.tenantId !== undefined) authorizeCase(current, actor);
        if (current.revision !== saved.revision) throw new KycError(409, 'idempotency_stale');
        return current;
      }
      const result = action();
      this.db.prepare('INSERT INTO requests(id, fingerprint, expires, payload, case_id) VALUES(?, ?, ?, ?, ?)')
        .run(id, fingerprint, new Date(Date.now() + 86400000).toISOString(),
          this.seal(Buffer.from(JSON.stringify({ id: result.id, revision: result.revision,
            ...(result.deleted ? { deleted: true } : {}) })), id), result.id);
      return result;
    });
  }

  purgeExpired(now = new Date().toISOString()) {
    return this.transaction(() => {
      const expired = this.db.prepare('SELECT id FROM cases WHERE expires <= ? AND legal_hold = 0').all(now);
      for (const row of expired) {
        this.db.prepare('DELETE FROM evidence WHERE case_id = ?').run(row.id);
        this.db.prepare('DELETE FROM verification_sessions WHERE case_id = ?').run(row.id);
        this.db.prepare('DELETE FROM cases WHERE id = ?').run(row.id);
        this.audit('kyc.retention.expired', null, randomUUID(), row.id);
      }
      this.db.prepare('DELETE FROM requests WHERE expires <= ?').run(now);
      return expired.length;
    });
  }

  close() { this.db.close(); }
}