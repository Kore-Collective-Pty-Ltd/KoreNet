#!/usr/bin/env python3
"""Bash script for deploying Sentinel.KoreNet.Web"""

BASH_SCRIPT = """
#!/bin/bash
set -e

# ROOT_DIR=$(pwd)
SRC_DIR="$ROOT_DIR/src"
APP_DIR="$SRC_DIR/Sentinel.KoreNet.Web"

# echo "🚀 Bootstrapping Sentinel.KoreNet.Web"

# 1. Scaffold Blazor Server project if not exists
mkdir -p "$SRC_DIR"
# cd "$SRC_DIR"
if [ ! -d "$APP_DIR" ]; then
#   dotnet new blazorserver -n Sentinel.KoreNet.Web --framework net9.0
fi

# cd "$APP_DIR"

# 2. Program.cs (Key Vault + LICK dual signature support)
cat > Program.cs <<'CSHARP'
using Microsoft.AspNetCore.Components;
using Microsoft.AspNetCore.Components.Web;
using Azure.Identity;
using System.Text.Json;
using System.Text;
using System.Security.Cryptography;
using System.Net.Http.Headers;

var builder = WebApplication.CreateBuilder(args);

// Load secrets from Azure Key Vault
builder.Configuration.AddAzureKeyVault(
    new Uri("https://koreconfigsa.vault.azure.net/"),
    new DefaultAzureCredential()
);

builder.Services.AddRazorPages();
builder.Services.AddServerSideBlazor();
builder.Services.AddHttpClient<TriggerService>();

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/Error");
    app.UseHsts();
}

app.UseHttpsRedirection();
app.UseStaticFiles();
app.UseRouting();

app.MapBlazorHub();
app.MapFallbackToPage("/_Host");

app.Run();

// Trigger Service with LICK dual signatures
public class TriggerService
{
    private readonly HttpClient _http;
    private readonly IConfiguration _config;

    public TriggerService(HttpClient http, IConfiguration config)
    {
        _http = http;
        _config = config;
    # }

    private string SignPayload(string payload, string key)
    {
        using var hmac = new HMACSHA512(Encoding.UTF8.GetBytes(key));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        return Convert.ToBase64String(hash);
    # }

    public async Task<HttpResponseMessage> RaiseTriggerAsync(object payload)
    {
        var opsUrl = _config["SENTINEL_OPS_URL"];
        var token  = _config["SENTINEL_TOKEN"];
        var keyBwm = _config["LICK_KEY_BWM"];
        var keyBenjii = _config["LICK_KEY_BENJII"];

        var jsonPayload = JsonSerializer.Serialize(payload);
        var sigBwm = SignPayload(jsonPayload, keyBwm);
        var sigBenjii = SignPayload(jsonPayload, keyBenjii);

        var envelope = new
        {
            payload,
            security = new
            {
                required = new[] { "X-LICK-SIGNATURE-BWM", "X-LICK-SIGNATURE-BENJII" },
                signatures = new[]
                {
                    new { signer = "B.W. Maiden", alg = "HMACSHA512", sig = sigBwm },
                    new { signer = "General Benjii", alg = "HMACSHA512", sig = sigBenjii }
                }
            # }
        };

        var req = new HttpRequestMessage(HttpMethod.Post, $"{opsUrl}/api/krpt/triggers")
        {
            Content = new StringContent(JsonSerializer.Serialize(envelope), Encoding.UTF8, "application/json")
        };
        req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        return await _http.SendAsync(req);
    # }
}
CSHARP

# 3. Razor pages
mkdir -p Pages

cat > Pages/RaiseTrigger.razor <<'RAZOR'
@page "/raise"
@inject TriggerService TriggerService

<h3>Raise KRPT Trigger</h3>

<textarea @bind="payload" rows="10" cols="80"></textarea>
<br />
<button @onclick="SubmitTrigger">Submit</button>

<p>@status</p>

@code {
    private string payload = "{ \"workflowName\": \"example\", \"description\": \"Demo\" }";
    private string status = "";

    private async Task SubmitTrigger()
    {
        var doc = JsonSerializer.Deserialize<object>(payload);
        var res = await TriggerService.RaiseTriggerAsync(doc);
        status = $"Response: {res.StatusCode}";
    }
}
RAZOR

cat > Pages/Monitor.razor <<'RAZOR'
@page "/monitor"

<h3>Monitor Triggers</h3>
<p>This will list all current triggers from Sentinel Ops (to be wired).</p>
RAZOR

# 4. Create ZIP
# cd "$ROOT_DIR"
zip -r Sentinel.KoreNet.Web.zip src/Sentinel.KoreNet.Web

# echo "✅ Sentinel.KoreNet.Web.zip created at $ROOT_DIR"
"""

if __name__ == "__main__":
    import subprocess

    subprocess.run(BASH_SCRIPT, shell=True)
