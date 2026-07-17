using System.Text.Json;
using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public class ScriptRunnerService
{
    private readonly ILogger<ScriptRunnerService> _logger;

    public ScriptRunnerService(ILogger<ScriptRunnerService> logger)
    {
        _logger = logger;
    }

    public async Task<ProcessResult> ExecuteDeployment(JsonElement payload)
    {
        var template = payload.GetProperty("template").GetString();
        var environment = payload.GetProperty("environment").GetString();
        
        _logger.LogInformation("Executing deployment: {Template} to {Environment}", template, environment);
        
        return new ProcessResult { Success = true };
    }

    public async Task<ProcessResult> ExecuteBicepTemplate(string templatePath, Dictionary<string, object> parameters)
    {
        _logger.LogInformation("Executing Bicep template: {TemplatePath}", templatePath);
        
        return new ProcessResult { Success = true };
    }

    public async Task<ProcessResult> ExecuteHelmChart(string chartName, string @namespace, Dictionary<string, object> values)
    {
        _logger.LogInformation("Deploying Helm chart: {ChartName} to namespace {Namespace}", chartName, @namespace);
        
        return new ProcessResult { Success = true };
    }
}
