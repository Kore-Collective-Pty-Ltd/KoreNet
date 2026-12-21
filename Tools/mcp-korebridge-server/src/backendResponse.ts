import { z } from 'zod';

const backendResponseSchema = z.union([
  z.record(z.unknown()).refine((record) => Object.keys(record).length > 0),
  z.array(z.unknown()),
]);

export function parseBackendResponse(text: string, contentType: string | null): object {
  const mediaType = contentType?.split(';')[0].trim().toLowerCase();
  if (!mediaType || !/^application\/(?:json|[a-z0-9.+-]+\+json)$/.test(mediaType)) {
    throw new Error('Backend response must have a JSON content type');
  }
  let body: unknown;
  try {
    body = JSON.parse(text) as unknown;
  } catch {
    throw new Error('Backend response must contain valid JSON');
  }
  if (!backendResponseSchema.safeParse(body).success) {
    throw new Error('Backend response must be a nonempty JSON object or an array');
  }
  return body as object;
}