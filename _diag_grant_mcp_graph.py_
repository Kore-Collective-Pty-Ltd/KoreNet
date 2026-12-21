import json, subprocess, sys

SP_ID = "de95218f-d896-46d4-b41a-36334ec1fde6"  # uami-mcp-graph-korenet-prod
GRAPH_SP_ID = "5ae7f01a-c7ea-4bd9-8de5-c1fdf41483e1"  # Microsoft Graph SP in this tenant

ROLES = {
    "e12dae10-5a57-4817-b79d-dfbec5348930": "AppCatalog.Read.All",
    "59a6b24b-4225-4393-8165-ebaec5f55d7a": "Group.Read.All",
    "7b2449af-6ccd-4f4d-9f78-e550c193f0d1": "ChannelMessage.Read.All",
    "2280dda6-0bfd-44ee-a2f4-cb867cfc4c1e": "Team.ReadBasic.All",
    "5dad17ba-f6cc-4954-a5a2-a0dcc95154f0": "TeamsAppInstallation.ReadWriteForTeam.All",
    "475ebe88-f071-4bd7-af2b-642952bd4986": "TeamworkAppSettings.Read.All",
    "df021288-bdef-4463-88db-98f22de89214": "User.Read.All",
    "dfb0dd15-61de-45b2-be36-d6a69fba3c79": "Teamwork.Migrate.All",
    "660b7406-55f1-41ca-a0ed-0b035e182f3e": "Channel.ReadBasic.All",
}

URI = f"https://graph.microsoft.com/v1.0/servicePrincipals/{SP_ID}/appRoleAssignments"

for role_id, role_name in ROLES.items():
    body = json.dumps({
        "principalId": SP_ID,
        "resourceId": GRAPH_SP_ID,
        "appRoleId": role_id,
    })
    # Write body to temp file to avoid shell escaping issues
    tmp = f"C:\\Code\\KoreNetFinal\\KoreNet\\_diag_grant_{role_id[:8]}.json"
    with open(tmp, "w") as f:
        f.write(body)
    
    result = subprocess.run(
        f'az rest --method POST --uri "{URI}" --body @{tmp}',
        capture_output=True, text=True, shell=True
    )
    if result.returncode == 0:
        print(f"GRANTED: {role_name}")
    elif "Conflict" in result.stderr or "already exists" in result.stderr.lower():
        print(f"ALREADY: {role_name}")
    else:
        err = result.stderr.strip()[:200]
        print(f"FAILED:  {role_name} -> {err}")
