import type { ServerResponse } from 'node:http';

export type ResponseOutcome = 'finished' | 'event-stream-closed' | 'interrupted';

export type ResponseDetails = {
  method: string;
  statusCode: number;
  durationMs: number;
};

export function observeResponseLifecycle(
  response: ServerResponse,
  method: string,
  report: (outcome: ResponseOutcome, details: ResponseDetails) => void,
): void {
  const started = performance.now();
  let reported = false;
  const finish = (): void => emit('finished');
  const close = (): void => {
    if (response.writableFinished) emit('finished');
    else emit(method === 'GET' ? 'event-stream-closed' : 'interrupted');
  };
  const emit = (outcome: ResponseOutcome): void => {
    if (reported) return;
    reported = true;
    response.off('finish', finish);
    response.off('close', close);
    report(outcome, {
      method,
      statusCode: response.statusCode,
      durationMs: Math.round(performance.now() - started),
    });
  };
  response.once('finish', finish);
  response.once('close', close);
}