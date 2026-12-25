import { spawn } from 'node:child_process';

export interface AsyncProcessResult {
  status: 'COMPLETED' | 'FAILED';
  exitCode: number | null;
  stdoutTail: string;
  stderrTail: string;
}

interface AsyncProcessOptions {
  cwd: string;
  env: NodeJS.ProcessEnv;
  timeoutMs: number;
  stdoutMaximumLength?: number;
  stderrMaximumLength?: number;
}

function appendTail(current: string, chunk: Buffer, maximumLength: number): string {
  return (current + chunk.toString('utf8')).slice(-maximumLength);
}

export function runAsyncProcess(
  command: string,
  args: string[],
  options: AsyncProcessOptions
): Promise<AsyncProcessResult> {
  return new Promise((resolve) => {
    const child = spawn(command, args, {
      cwd: options.cwd,
      env: options.env,
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdoutTail = '';
    let stderrTail = '';
    let timedOut = false;
    let settled = false;
    const stdoutMaximumLength = options.stdoutMaximumLength ?? 8000;
    const stderrMaximumLength = options.stderrMaximumLength ?? 3000;

    child.stdout.on('data', (chunk: Buffer) => {
      stdoutTail = appendTail(stdoutTail, chunk, stdoutMaximumLength);
    });
    child.stderr.on('data', (chunk: Buffer) => {
      stderrTail = appendTail(stderrTail, chunk, stderrMaximumLength);
    });

    const timeout = setTimeout(() => {
      timedOut = true;
      stderrTail = `${stderrTail}\nProcess timed out after ${options.timeoutMs}ms`.slice(-stderrMaximumLength);
      child.kill('SIGKILL');
    }, options.timeoutMs);

    const finish = (exitCode: number | null): void => {
      if (settled) return;
      settled = true;
      clearTimeout(timeout);
      resolve({
        status: !timedOut && exitCode === 0 ? 'COMPLETED' : 'FAILED',
        exitCode,
        stdoutTail,
        stderrTail,
      });
    };

    child.on('error', (error) => {
      stderrTail = appendTail(stderrTail, Buffer.from(error.message), stderrMaximumLength);
      finish(null);
    });
    child.on('close', (exitCode) => finish(exitCode));
  });
}
