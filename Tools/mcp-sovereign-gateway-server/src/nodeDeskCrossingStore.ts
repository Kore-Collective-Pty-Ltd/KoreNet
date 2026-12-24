import { createHash, randomUUID } from 'node:crypto';
import { lstatSync, mkdirSync, openSync, writeFileSync, fsyncSync, closeSync, renameSync, readFileSync, readdirSync, rmdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

type RecordValue = Record<string, unknown>;

/** Local desk metadata only; never a bank acknowledgement or settlement ledger.
 * Requires a shared durable volume. No in-memory or temporary-directory fallback.
 * Publication uses a per-reference exclusive directory and same-volume rename.
 * A crash before publication deliberately leaves a lock for operator review.
 */
export class NodeDeskCrossingStore {
  private readonly directory: string | undefined;

  constructor(directory: string | undefined) {
    this.directory = directory;
  }

  private root(): string {
    if (!this.directory || !statSync(this.directory).isDirectory())
      throw new Error('Node Desk durable crossing store is unavailable');
    return this.directory;
  }

  private key(reference: string): string {
    if (!reference || reference.length > 512) throw new Error('Invalid crossing reference');
    return createHash('sha256').update(reference).digest('hex');
  }

  private exists(path: string): boolean {
    try { lstatSync(path); return true; }
    catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') return false;
      throw error;
    }
  }

  private read(path: string): RecordValue {
    const record: unknown = JSON.parse(readFileSync(path, 'utf8'));
    if (!record || typeof record !== 'object' || Array.isArray(record))
      throw new Error('Invalid persisted crossing record');
    return record as RecordValue;
  }

  create(reference: string, record: RecordValue): void {
    const root = this.root();
    const key = this.key(reference);
    if (record.reference !== reference) throw new Error('Crossing reference mismatch');
    const target = join(root, key + '.json');
    const lock = join(root, key + '.lock');
    mkdirSync(lock); // exclusive across replicas; existing lock requires reconciliation
    if (this.exists(target)) {
      rmdirSync(lock);
      throw new Error('Crossing reference already exists; inspect existing record');
    }
    const temp = join(lock, randomUUID() + '.tmp');
    const fd = openSync(temp, 'wx', 0o600);
    try {
      writeFileSync(fd, JSON.stringify(record), 'utf8');
      fsyncSync(fd);
    } finally {
      closeSync(fd);
    }
    // No overwrite by cooperating writers: all writers hold the same lock.
    // A failed write/rename leaves the lock intact; do not silently retry.
    renameSync(temp, target);
    rmdirSync(lock);
  }

  update(reference: string, mutate: (current: RecordValue) => RecordValue): RecordValue {
    const root = this.root();
    const key = this.key(reference);
    const target = join(root, key + '.json');
    const lock = join(root, key + '.lock');
    mkdirSync(lock); // exclusive across replicas; existing lock requires reconciliation
    try {
      if (!this.exists(target)) throw new Error('Crossing reference does not exist; create before update');
      const current = this.read(target);
      if (current.reference !== reference) throw new Error('Persisted crossing reference mismatch');
      const next = mutate(current);
      if (!next || typeof next !== 'object' || Array.isArray(next)) throw new Error('Invalid crossing record from mutator');
      if (next.reference !== reference) throw new Error('Crossing reference mismatch');
      const temp = join(lock, randomUUID() + '.tmp');
      const fd = openSync(temp, 'wx', 0o600);
      try {
        writeFileSync(fd, JSON.stringify(next), 'utf8');
        fsyncSync(fd);
      } finally {
        closeSync(fd);
      }
      renameSync(temp, target);
      return next;
    } finally {
      rmdirSync(lock);
    }
  }

  get(reference: string): RecordValue | undefined {
    const root = this.root();
    const key = this.key(reference);
    const path = join(root, key + '.json');
    if (this.exists(path)) {
      const record = this.read(path);
      if (record.reference !== reference) throw new Error('Persisted crossing reference mismatch');
      return record;
    }
    if (this.exists(join(root, key + '.lock')))
      throw new Error('Crossing publication incomplete; reconciliation required');
    return undefined;
  }

  values(): RecordValue[] {
    const root = this.root();
    const entries = readdirSync(root);
    if (entries.some(name => /^[a-f0-9]{64}\.lock$/.test(name)))
      throw new Error('Crossing publication incomplete; reconciliation required');
    return entries.filter(name => /^[a-f0-9]{64}\.json$/.test(name)).map(name => {
      const record = this.read(join(root, name));
      if (typeof record.reference !== 'string' || this.key(record.reference) + '.json' !== name)
        throw new Error('Persisted crossing reference mismatch');
      return record;
    }).sort((a, b) => String(a.openedAt ?? '').localeCompare(String(b.openedAt ?? '')));
  }

  update(reference: string, mutate: (current: RecordValue) => RecordValue): RecordValue {
    const root = this.root();
    const key = this.key(reference);
    const target = join(root, key + '.json');
    const lock = join(root, key + '.lock');
    mkdirSync(lock);
    let published = false;
    let writeStarted = false;
    try {
      if (!this.exists(target)) throw new Error('Cannot update a record that does not exist');
      const current = this.read(target);
      if (current.reference !== reference) throw new Error('Persisted crossing reference mismatch');
      const updated = mutate(current);
      if (!updated || updated.reference !== reference) throw new Error('Updated crossing reference mismatch');
      const temp = join(lock, randomUUID() + '.tmp');
      writeStarted = true;
      const fd = openSync(temp, 'wx', 0o600);
      try {
        writeFileSync(fd, JSON.stringify(updated), 'utf8');
        fsyncSync(fd);
      } finally {
        closeSync(fd);
      }
      renameSync(temp, target);
      published = true;
      return updated;
    } finally {
      if (published || !writeStarted) rmdirSync(lock);
    }
  }
}
