import { appConfig } from '../config';
import type {
  ForceBankSettlementRequest,
  ForceBankSettlementResponse,
  RetrieveBankConfirmationRequest,
  BankConfirmationSlipResult,
  SettlementRailCatalogue,
} from './types';

export async function getSettlementRails(koreId: string): Promise<SettlementRailCatalogue> {
  const res = await fetch(`${appConfig.apiBaseUrl}/api/settlement/rails?koreId=${encodeURIComponent(koreId)}`, {
    headers: { Accept: 'application/json' },
    credentials: 'same-origin',
    cache: 'no-store',
  });
  const body = await res.json() as SettlementRailCatalogue;
  if (!res.ok) throw new Error(`Rail catalogue unavailable (${res.status})`);
  return body;
}

async function post<TBody, TResult>(path: string, body: TBody, correlationId: string): Promise<TResult> {
  const serializedBody = JSON.stringify(body);
  const res = await fetch(`${appConfig.apiBaseUrl}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      'X-Correlation-Id': correlationId,
      // Idempotency-Key travels in the body; also sent as a header for gateway visibility.
    },
    body: serializedBody,
    credentials: 'same-origin',
  });

  const text = await res.text();
  let parsed: unknown = text;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    // keep raw text
  }

  if (!res.ok) {
    // The backend returns the real downstream body for FAILED/REJECTED — surface it.
    const err = new Error(`API ${res.status}`) as Error & { status: number; body: unknown };
    err.status = res.status;
    err.body = parsed;
    throw err;
  }
  return parsed as TResult;
}

export function newUuid(): string {
  return crypto.randomUUID();
}

export function forceBankResettleResync(
  request: ForceBankSettlementRequest,
): Promise<ForceBankSettlementResponse> {
  return post('/api/settlement/force-bank-resettle-resync', request, request.correlationId);
}

export function retrieveBankConfirmation(
  request: RetrieveBankConfirmationRequest,
): Promise<BankConfirmationSlipResult> {
  return post('/api/settlement/retrieve-bank-confirmation', request, request.correlationId);
}
