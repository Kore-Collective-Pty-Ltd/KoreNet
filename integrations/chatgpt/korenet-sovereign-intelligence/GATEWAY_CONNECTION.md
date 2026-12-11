# Gateway connection — 0.20.4

The host App previously referenced by this package was unavailable (404). The repaired KoreNet Sovereign Gateway was registered through ChatGPT's custom MCP setup. Its actual App ID, read back from its own package, is asdk_app_6b1c4422e7b48191b96f1208601f26b1. The original Sovereign Intelligence plugin identity, audience, crest, prompts, 50 skills and 13 MCP declarations are preserved.

Host settings show a primary account connected on 11 December 2026. The permission reader records the existing KoreNet.Read and KoreNet.Write resource scopes. This confirms the host account/grant record; authenticated tools/list and a harmless tool call still require verification.

The explicit client uses b145aae8-d696-45db-b2f3-edb06cf75c32, the Entra authorization endpoint and https://mcp-sovereign.korenet.cloud/oauth/token with client authentication none. ChatGPT stores no client secret. Dynamic registration is not selected. The exact callback is https://chatgpt.com/connector/oauth/6Uow2pAvDS6F. Only api:// application-ID scopes are selected, with openid, profile and offline_access.

The deployed gateway still advertises legacy OAuth metadata and currently redeems through its existing server-side credential. This repair does not claim that the workload-identity image is deployed. Keep the verified Entra federation trust and complete the digest-pinned rollout before claiming secretless backend authentication.

Gateway authentication does not grant access to another token audience. Direct GO LIVE, runbook, signing, memory, presence, knowledge and GBCC servers, and Microsoft Work IQ, retain their own supported authentication and permissions. Preserve downstream execution controls.
