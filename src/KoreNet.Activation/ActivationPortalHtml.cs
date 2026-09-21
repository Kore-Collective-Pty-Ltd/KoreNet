namespace KoreNet.Activation;

internal static class ActivationPortalHtml
{
    internal const string Page = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Activation Console</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,sans-serif;background:#050810;color:#e6edf3;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:16px 28px}
.topbar h1{font-size:20px;color:#a78bfa;letter-spacing:2px}
.main{padding:28px 32px;max-width:960px;margin:0 auto}
.card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:20px;margin-bottom:16px}
.card h2{font-size:15px;margin-bottom:12px;color:#58a6ff}
.endpoint{font-family:ui-monospace,monospace;font-size:12px;padding:8px 12px;background:#0d1117;border-radius:6px;margin:6px 0;border:1px solid #21262d}
.badge{display:inline-block;background:#1b4332;color:#3fb950;padding:4px 10px;border-radius:12px;font-size:11px;font-weight:600}
.meta{font-size:13px;color:#8b949e;line-height:1.6}
a{color:#58a6ff}
</style>
</head>
<body>
<div class="topbar">
  <h1>KORENET ACTIVATION</h1>
  <p class="meta" style="margin-top:6px">Phase 2 [byte 0x97] Activation state machine &amp; posting enforcement</p>
</div>
<div class="main">
  <div class="card">
    <h2>Service status <span class="badge">OPERATIONAL</span></h2>
    <p class="meta">Version 7.7.7 [byte 0xb7] KoreNet.Activation [byte 0xb7] gRPC :50051 [byte 0xb7] REST :8080</p>
  </div>
  <div class="card">
    <h2>REST endpoints (JSON)</h2>
    <div class="endpoint">POST /api/activation/start</div>
    <div class="endpoint">POST /api/activation/complete</div>
    <div class="endpoint">GET /api/activation/status/{epochId}</div>
    <div class="endpoint">GET /api/activation/history/{epochId}</div>
    <div class="endpoint">GET /api/activation/posting-allowed/{epochId}</div>
    <div class="endpoint">POST /api/activation/suspend</div>
    <div class="endpoint">POST /api/activation/resume</div>
    <div class="endpoint">POST /api/activation/deactivate</div>
  </div>
  <div class="card">
    <h2>Operations</h2>
    <p class="meta">Machine clients: send <code>Accept: application/json</code> to <a href="/?format=json">/</a> for the API index.</p>
    <p class="meta" style="margin-top:8px">Health: <a href="/health">/health</a> [byte 0xb7] Swagger: <a href="/swagger">/swagger</a></p>
  </div>
</div>
</body>
</html>
""";
}
