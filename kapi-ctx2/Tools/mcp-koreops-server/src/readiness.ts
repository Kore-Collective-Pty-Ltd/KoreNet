export async function checkBackendReadiness(
  probe: () => Promise<{ status: number }>,
): Promise<boolean> {
  const result = await probe();
  return result.status === 200;
}