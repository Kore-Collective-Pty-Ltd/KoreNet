"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.handleStatelessMcpHttpRequest = handleStatelessMcpHttpRequest;
const streamableHttp_js_1 = require("@modelcontextprotocol/sdk/server/streamableHttp.js");
async function handleStatelessMcpHttpRequest(createServer, req, res) {
    const server = createServer();
    const transport = new streamableHttp_js_1.StreamableHTTPServerTransport({
        sessionIdGenerator: undefined,
    });
    let closed = false;
    const close = () => {
        if (closed)
            return;
        closed = true;
        void transport.close().catch(() => undefined);
        void server.close().catch(() => undefined);
    };
    res.once('close', close);
    try {
        await server.connect(transport);
        await transport.handleRequest(req, res, req.body);
    }
    catch (error) {
        close();
        throw error;
    }
}
//# sourceMappingURL=statelessMcpHttp.js.map