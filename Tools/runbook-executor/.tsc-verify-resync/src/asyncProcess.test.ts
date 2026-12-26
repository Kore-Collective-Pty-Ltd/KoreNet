import { runAsyncProcess } from './asyncProcess';

describe('runAsyncProcess', () => {
  it('keeps the event loop responsive while the child is running', async () => {
    let processSettled = false;
    const processResult = runAsyncProcess(
      process.execPath,
      ['-e', "setTimeout(() => process.stdout.write('finished'), 150)"],
      { cwd: process.cwd(), env: process.env, timeoutMs: 2000 }
    ).finally(() => {
      processSettled = true;
    });

    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(processSettled).toBe(false);

    const result = await processResult;
    expect(result).toEqual({
      status: 'COMPLETED',
      exitCode: 0,
      stdoutTail: 'finished',
      stderrTail: '',
    });
  });

  it('fails closed when the child exceeds its timeout', async () => {
    const result = await runAsyncProcess(
      process.execPath,
      ['-e', 'setInterval(() => undefined, 1000)'],
      { cwd: process.cwd(), env: process.env, timeoutMs: 50 }
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('Process timed out after 50ms');
  });
});
