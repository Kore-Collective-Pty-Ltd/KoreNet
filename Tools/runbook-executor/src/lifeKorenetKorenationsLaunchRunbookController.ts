import {
  executeLifeKorenetKorenationsLaunchRunbook,
  type LifeKorenetKorenationsLaunchRunbookResult,
} from "./lifeKorenetKorenationsLaunchRunbookHandler";

type DispatchOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

export function dispatchLifeKorenetKorenationsLaunchRunbook(
  options: DispatchOptions,
): LifeKorenetKorenationsLaunchRunbookResult {
  return executeLifeKorenetKorenationsLaunchRunbook(options);
}
