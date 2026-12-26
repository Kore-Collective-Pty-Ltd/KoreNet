"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.hasExecutionFlag = hasExecutionFlag;
exports.hasExecutionIntentObject = hasExecutionIntentObject;
function hasExecutionFlag(parameters) {
    return (parameters['execute'] === true ||
        parameters['executionFlag'] === true ||
        parameters['execution_flag'] === true);
}
function hasExecutionIntentObject(parameters) {
    const camel = parameters['executionIntentObject'];
    const snake = parameters['execution_intent_object'];
    return ((typeof camel === 'object' && camel !== null && !Array.isArray(camel)) ||
        (typeof snake === 'object' && snake !== null && !Array.isArray(snake)));
}
//# sourceMappingURL=executionIntent.js.map