export function hasExecutionFlag(parameters: Record<string, unknown>): boolean {
  return (
    parameters['execute'] === true ||
    parameters['executionFlag'] === true ||
    parameters['execution_flag'] === true
  );
}

export function hasExecutionIntentObject(parameters: Record<string, unknown>): boolean {
  const camel = parameters['executionIntentObject'];
  const snake = parameters['execution_intent_object'];
  return (
    (typeof camel === 'object' && camel !== null && !Array.isArray(camel)) ||
    (typeof snake === 'object' && snake !== null && !Array.isArray(snake))
  );
}
