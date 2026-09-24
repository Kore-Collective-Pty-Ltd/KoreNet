/**
 * JsonLogger — the structured logging standard. Every line is JSON with a
 * stable shape: level, msg, timestamp, source, plus any bound/child fields.
 * Uses process std streams (never bare console.* in production paths).
 */

import type { Clock, Logger } from "../../core/ports";

export class JsonLogger implements Logger {
  constructor(
    private readonly source: string,
    private readonly clock: Clock,
    private readonly bound: Record<string, unknown> = {},
    private readonly sink: (line: string) => void = (l) =>
      process.stdout.write(`${l}\n`),
    private readonly errSink: (line: string) => void = (l) =>
      process.stderr.write(`${l}\n`),
  ) {}

  info(msg: string, fields: Record<string, unknown> = {}): void {
    this.sink(this.line("info", msg, fields));
  }

  warn(msg: string, fields: Record<string, unknown> = {}): void {
    this.sink(this.line("warn", msg, fields));
  }

  error(msg: string, fields: Record<string, unknown> = {}): void {
    this.errSink(this.line("error", msg, fields));
  }

  child(fields: Record<string, unknown>): Logger {
    return new JsonLogger(
      this.source,
      this.clock,
      { ...this.bound, ...fields },
      this.sink,
      this.errSink,
    );
  }

  private line(
    level: string,
    msg: string,
    fields: Record<string, unknown>,
  ): string {
    return JSON.stringify({
      level,
      msg,
      timestamp: this.clock.nowIso(),
      source: this.source,
      ...this.bound,
      ...fields,
    });
  }
}
