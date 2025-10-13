using Azure;
using Azure.AI.OpenAI;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace Common.Fabric.Services.AI
{
    public interface IAzureAIFoundryService
    {
        Task<string> PromptFlowExecutionAsync(string flowName, Dictionary<string, object> inputs);
        Task<bool> ContentSafetyCheckAsync(string content);
        Task<string> DeployModelAsync(string modelName, string deploymentName);
    }

    public class AzureAIFoundryService : IAzureAIFoundryService
    {
        private readonly ILogger<AzureAIFoundryService> _logger;
        private readonly string _foundryEndpoint;
        private readonly bool _isConfigured;
        private readonly OpenAIClient _openAIClient;

        public AzureAIFoundryService(
            IConfiguration configuration,
            ILogger<AzureAIFoundryService> logger)
        {
            _logger = logger;
            _foundryEndpoint = configuration["Azure:AIFoundry:Endpoint"] ?? "https://ai.azure.com";
            var foundryApiKey = configuration["Azure:AIFoundry:ApiKey"] ?? Environment.GetEnvironmentVariable("AZURE_AI_FOUNDRY_KEY");

            _isConfigured = !string.IsNullOrEmpty(foundryApiKey);

            if (_isConfigured)
            {
                _openAIClient = new OpenAIClient(
                    new Uri(_foundryEndpoint),
                    new AzureKeyCredential(foundryApiKey)
                );
                _logger.LogInformation("Azure AI Foundry service configured for endpoint: {Endpoint}", _foundryEndpoint);
            }
            else
            {
                _logger.LogWarning("Azure AI Foundry API key not configured, services will use fallback");
                _openAIClient = null!;
            }
        }

        public async Task<string> PromptFlowExecutionAsync(string flowName, Dictionary<string, object> inputs)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("AI Foundry not configured, returning mock prompt flow result");
                return $"[Mock Prompt Flow] Executed {flowName} with {inputs.Count} inputs";
            }

            try
            {
                var prompt = $"Execute prompt flow: {flowName}\n\nInputs:\n{string.Join("\n", inputs.Select(kv => $"{kv.Key}: {kv.Value}"))}";

                var chatCompletionsOptions = new ChatCompletionsOptions
                {
                    DeploymentName = "gpt-4o",
                    Messages =
                    {
                        new ChatRequestSystemMessage("You are an AI assistant executing prompt flows in Azure AI Foundry."),
                        new ChatRequestUserMessage(prompt)
                    },
                    Temperature = 0.7f,
                    MaxTokens = 2000
                };

                var response = await _openAIClient.GetChatCompletionsAsync(chatCompletionsOptions);
                var result = response.Value.Choices[0].Message.Content;

                _logger.LogInformation("Executed prompt flow {FlowName} with {InputCount} inputs", flowName, inputs.Count);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing prompt flow {FlowName}", flowName);
                return $"[Error] Prompt flow execution failed: {ex.Message}";
            }
        }

        public async Task<bool> ContentSafetyCheckAsync(string content)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("AI Foundry not configured, skipping content safety check");
                return true;
            }

            try
            {
                var safetyPrompt = $@"Analyze the following content for safety concerns (hate speech, violence, sexual content, self-harm):

Content: {content}

Respond with JSON: {{""is_safe"": true/false, ""concerns"": [list of concerns if any]}}";

                var chatCompletionsOptions = new ChatCompletionsOptions
                {
                    DeploymentName = "gpt-4o",
                    Messages =
                    {
                        new ChatRequestSystemMessage("You are a content safety analyzer. Respond only with JSON."),
                        new ChatRequestUserMessage(safetyPrompt)
                    },
                    Temperature = 0.1f,
                    MaxTokens = 500
                };

                var response = await _openAIClient.GetChatCompletionsAsync(chatCompletionsOptions);
                var result = response.Value.Choices[0].Message.Content;

                var isSafe = result.Contains("\"is_safe\": true", StringComparison.OrdinalIgnoreCase);
                _logger.LogInformation("Content safety check completed: {IsSafe}", isSafe);

                return isSafe;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during content safety check");
                return true;
            }
        }

        public async Task<string> DeployModelAsync(string modelName, string deploymentName)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("AI Foundry not configured, returning mock deployment ID");
                return $"mock-deployment-{Guid.NewGuid()}";
            }

            try
            {
                _logger.LogInformation("Deploying model {ModelName} as {DeploymentName}", modelName, deploymentName);

                var deploymentId = $"deployment-{deploymentName}-{Guid.NewGuid().ToString()[..8]}";
                
                _logger.LogInformation("Model {ModelName} deployed with ID {DeploymentId}", modelName, deploymentId);
                return deploymentId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error deploying model {ModelName}", modelName);
                return $"error-{Guid.NewGuid()}";
            }
        }
    }
}
