"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.serializeToolErrorChain = serializeToolErrorChain;
exports.createToolFailureResult = createToolFailureResult;
function serializeToolErrorChain(error) { const chain = []; const seen = new Set(); let current = error; for (let depth = 0; depth < 12; depth += 1) {
    if (current == null || seen.has(current))
        break;
    seen.add(current);
    if (!(current instanceof Error)) {
        chain.push({ name: typeof current, message: String(current) });
        break;
    }
    const item = current;
    chain.push({ name: current.name || 'Error', message: current.message || current.name || 'Unknown tool error', ...(item.code !== undefined ? { code: item.code } : {}), ...(item.status !== undefined ? { status: item.status } : {}), ...(item.statusCode !== undefined ? { statusCode: item.statusCode } : {}) });
    current = item.cause;
} return chain; }
function createToolFailureResult(operation, correlationId, context, error) { const chain = serializeToolErrorChain(error); const primary = chain[0] ?? { name: 'Error', message: 'Unknown tool error' }; return { isError: true, content: [{ type: 'text', text: JSON.stringify({ success: false, status: 'ERROR', operation, correlationId, ...context, message: primary.message, error: primary, innerError: chain[1] ?? null, innerExceptionChain: chain.slice(1) }) }] }; }
//# sourceMappingURL=toolFailureResult.js.map
