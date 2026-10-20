# Starts the KoreNet MCP mTLS proxy in the background.
# Client cert material lives in %USERPROFILE%\.korenet-mtls (outside the repo).
$env:KORENET_MTLS_CERT = "$env:USERPROFILE\.korenet-mtls\devin-agent-mtls-chain.pem"
$env:KORENET_MTLS_KEY  = "$env:USERPROFILE\.korenet-mtls\devin-agent-mtls.key"

$node = "C:\Program Files\nodejs\node.exe"
$script = "C:\Code\KoreNetFinal\KoreNet\Tools\mcp-mtls-proxy\proxy.js"
$log = "$env:TEMP\korenet-mcp-mtls-proxy.log"

while ($true) {
    & $node $script *>> $log
    Start-Sleep -Seconds 5
}
