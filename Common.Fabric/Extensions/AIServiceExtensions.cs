using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Services.AI;
using Azure.Messaging.EventGrid;
using Azure.Identity;
using Azure.AI.OpenAI;

namespace Common.Fabric.Extensions
{
    public static class AIServiceExtensions
    {
        public static IServiceCollection AddComprehensiveAIOrchestration(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.AddSingleton<IComprehensiveAIOrchestrator, ComprehensiveAIOrchestrator>();
            services.AddSingleton<IEnterpriseAIOrchestrator, EnterpriseAIOrchestrator>();

            services.AddSingleton<ISentinelPersonaService, SentinelPersonaService>();
            services.AddSingleton<ISentinelAgent, SentinelLeadOrchestrator>();
            services.AddSingleton<IBryanFuryAgent, BryanFuryInfrastructureArchitect>();
            services.AddSingleton<IAnanziAgent, AnanziChaosEngineer>();
            services.AddSingleton<IDominatrixAgent, DominatrixComplianceEnforcer>();
            services.AddSingleton<IOracleAgent, OraclePredictiveAnalytics>();
            services.AddSingleton<IInspectorGadgetAgent, InspectorGadgetForensics>();
            services.AddSingleton<IScribeAgent, ScribeDocumentationMaster>();
            services.AddSingleton<IBWMaidenAgent, BWMaidenFinancialOperations>();
            services.AddSingleton<IMASSOrchestrator, MASSMultiAgentSystem>();
            services.AddSingleton<IKoreConXMaster, KoreConXPlatformIntegration>();
            services.AddSingleton<IFrontlinersAgent, FrontlinersSecurityTeam>();

            services.AddSingleton<ISniffSniffAI, SniffSniffTransactionMonitoring>();
            services.AddSingleton<ISniffSniffAnalyzer, SniffSniffAnomalyDetector>();
            services.AddSingleton<ISniffSniffQuantum, SniffSniffQuantumAnalysis>();

            services.AddSingleton<IHummingbirdService, HummingbirdEventProcessor>();
            services.AddSingleton<IHummingbirdStream, HummingbirdRealtimeStream>();
            services.AddSingleton<IHummingbirdQuantum, HummingbirdQuantumPriority>();

            services.AddSingleton<IKoreAIService, KoreAIModelRouter>();
            services.AddSingleton<IKoreAIOrchestrator, KoreAIOrchestrationEngine>();
            services.AddSingleton<IKoreAIModelRegistry, KoreAIModelRegistry>();

            services.AddSingleton<IDevinAIService, DevinAIAutonomousOperations>();
            services.AddSingleton<IDevinAIInfrastructure, DevinAIInfrastructureAutomation>();
            services.AddSingleton<IDevinAISelfHealing, DevinAISelfHealingEngine>();

            var eventGridEndpoint = configuration["Azure:EventGrid:Endpoint"] 
                ?? "https://korenet-eventgrid.eastus-1.eventgrid.azure.net/api/events";
            var eventGridKey = configuration["Azure:EventGrid:Key"];
            
            services.AddSingleton(sp => 
                new EventGridPublisherClient(
                    new Uri(eventGridEndpoint),
                    new AzureKeyCredential(eventGridKey ?? string.Empty)
                )
            );

            services.AddSignalR()
                .AddAzureSignalR(options =>
                {
                    options.ConnectionString = configuration["Azure:SignalR:ConnectionString"];
                    options.ServerStickyMode = Microsoft.Azure.SignalR.ServerStickyMode.Required;
                });

            services.AddSingleton<IMicrosoftFabricService, MicrosoftFabricIntegration>();
            services.AddSingleton<IFabricDataPipeline, FabricDataPipelineService>();
            services.AddSingleton<IFabricOneLake, FabricOneLakeService>();
            services.AddSingleton<IFabricAnalytics, FabricRealtimeAnalytics>();
            services.AddSingleton<IFabricPowerBI, FabricPowerBIService>();

            services.AddSingleton<INVIDIAFoundryService>(sp =>
                new NVIDIAFoundryService(
                    resourceName: "korenet-nvidia-rth-foundry",
                    endpoint: "https://korenet-nvidia-rth-foundry.azure.nvidia.com",
                    apiKey: configuration["NVIDIA:RTHFoundry:ApiKey"]
                )
            );
            services.AddSingleton<INVIDIAInferenceService, NVIDIAInferenceService>();
            services.AddSingleton<INVIDIANIMService, NVIDIANIMService>();
            services.AddSingleton<INVIDIATritonService, NVIDIATritonInferenceServer>();

            services.AddSingleton<IAzureAIFoundryService>(sp =>
                new AzureAIFoundryService(
                    projectName: "korenet-ai-foundry",
                    endpoint: configuration["Azure:AIFoundry:Endpoint"],
                    credential: new DefaultAzureCredential()
                )
            );
            services.AddSingleton<IAzureAIModelDeployment, AzureAIModelDeploymentService>();
            services.AddSingleton<IAzureAIPromptFlow, AzureAIPromptFlowService>();
            services.AddSingleton<IAzureAIContentSafety, AzureAIContentSafetyService>();
            services.AddSingleton<IAzureAIFineTuning, AzureAIFineTuningService>();

            services.AddSingleton<IAzureMLService>(sp =>
                new AzureMLService(
                    workspaceName: "korenet-ml-workspace",
                    subscriptionId: configuration["Azure:SubscriptionId"],
                    resourceGroup: "korenet-prod",
                    credential: new DefaultAzureCredential()
                )
            );
            services.AddSingleton<IAzureMLModelRegistry, AzureMLModelRegistryService>();
            services.AddSingleton<IAzureMLInference, AzureMLInferenceService>();
            services.AddSingleton<IAzureMLAutoML, AzureMLAutoMLService>();
            services.AddSingleton<IAzureMLPipelines, AzureMLPipelineService>();

            services.AddSingleton<ICrossSystemIntegration, CrossSystemIntegrationService>();
            services.AddSingleton<ITelemetryCollector, ComprehensiveTelemetryCollector>();
            services.AddSingleton<IAuditTrailRecorder, ComprehensiveAuditTrailRecorder>();

            services.AddScoped<IPersonaEngagementService, PersonaEngagementService>();
            services.AddScoped<IAzureEventGridService, AzureEventGridService>();
            services.AddHttpClient<IMicrosoftFabricService, MicrosoftFabricService>();
            services.AddHttpClient<INvidiaRTHFoundryService, NvidiaRTHFoundryService>();
            services.AddScoped<IAzureAIFoundryService, AzureAIFoundryService>();
            services.AddHttpClient<IAzureMachineLearningService, AzureMachineLearningService>();

            return services;
        }

        public static IServiceCollection AddProductionAIConfiguration(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<AIOrchestrationConfig>(options =>
            {
                options.SentinelPersonasEnabled = true;
                options.SniffSniffEnabled = true;
                options.HummingbirdEnabled = true;
                options.KoreAIEnabled = true;
                options.DevinAIEnabled = true;
                options.EventGridEnabled = true;
                options.SignalREnabled = true;
                options.MicrosoftFabricEnabled = true;
                options.NVIDIAFoundryEnabled = true;
                options.AzureAIFoundryEnabled = true;
                options.AzureMLEnabled = true;

                options.DefaultAILevel = "MilitaryGrade";
                options.ParallelExecutionEnabled = true;
                options.MaxConcurrentOperations = 10;
                options.QuantumAnalysisEnabled = true;
                options.SelfHealingEnabled = true;
                options.AutoScalingEnabled = true;

                options.NVIDIAConfig = new NVIDIAConfig
                {
                    ResourceName = "korenet-nvidia-rth-foundry",
                    Endpoint = "https://korenet-nvidia-rth-foundry.azure.nvidia.com",
                    GPUCount = 8,
                    GPUType = "NVIDIA A100",
                    QuantizationMode = "FP16",
                    MaxBatchSize = 32,
                    ModelOptimization = "max_throughput"
                };

                options.AzureAIFoundryConfig = new AzureAIFoundryConfig
                {
                    ProjectName = "korenet-ai-foundry",
                    EnablePromptFlow = true,
                    EnableContentSafety = true,
                    EnableFineTuning = true,
                    DefaultDeploymentCapacity = 100
                };

                options.AzureMLConfig = new AzureMLConfig
                {
                    WorkspaceName = "korenet-ml-workspace",
                    ComputeType = "AmlCompute",
                    InstanceType = "Standard_NC24ads_A100_v4",
                    MinInstances = 2,
                    MaxInstances = 10,
                    AutoScalingEnabled = true
                };

                options.FabricConfig = new FabricConfig
                {
                    WorkspaceName = "korenet-workspace",
                    LakehouseName = "korenet-lakehouse",
                    EnableRealtimeAnalytics = true,
                    EnablePowerBI = true
                };

                options.EventGridTopics = new[]
                {
                    "ai-orchestration-events",
                    "sentinel-persona-events",
                    "sniffsniff-monitoring-events",
                    "hummingbird-realtime-events",
                    "kore-ai-inference-events",
                    "devin-ai-automation-events",
                    "nvidia-foundry-events",
                    "azure-ai-foundry-events",
                    "azure-ml-events",
                    "microsoft-fabric-events"
                };

                options.MaxLatencyMs = 1000;
                options.TargetThroughputTPS = 10000;
                options.SuccessRateThreshold = 0.999;
            });

            return services;
        }
    }

    public class AIOrchestrationConfig
    {
        public bool SentinelPersonasEnabled { get; set; }
        public bool SniffSniffEnabled { get; set; }
        public bool HummingbirdEnabled { get; set; }
        public bool KoreAIEnabled { get; set; }
        public bool DevinAIEnabled { get; set; }
        public bool EventGridEnabled { get; set; }
        public bool SignalREnabled { get; set; }
        public bool MicrosoftFabricEnabled { get; set; }
        public bool NVIDIAFoundryEnabled { get; set; }
        public bool AzureAIFoundryEnabled { get; set; }
        public bool AzureMLEnabled { get; set; }
        public string DefaultAILevel { get; set; } = "MilitaryGrade";
        public bool ParallelExecutionEnabled { get; set; }
        public int MaxConcurrentOperations { get; set; }
        public bool QuantumAnalysisEnabled { get; set; }
        public bool SelfHealingEnabled { get; set; }
        public bool AutoScalingEnabled { get; set; }
        public NVIDIAConfig? NVIDIAConfig { get; set; }
        public AzureAIFoundryConfig? AzureAIFoundryConfig { get; set; }
        public AzureMLConfig? AzureMLConfig { get; set; }
        public FabricConfig? FabricConfig { get; set; }
        public string[]? EventGridTopics { get; set; }
        public int MaxLatencyMs { get; set; }
        public int TargetThroughputTPS { get; set; }
        public double SuccessRateThreshold { get; set; }
    }

    public class NVIDIAConfig
    {
        public string ResourceName { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public int GPUCount { get; set; }
        public string GPUType { get; set; } = string.Empty;
        public string QuantizationMode { get; set; } = string.Empty;
        public int MaxBatchSize { get; set; }
        public string ModelOptimization { get; set; } = string.Empty;
    }

    public class AzureAIFoundryConfig
    {
        public string ProjectName { get; set; } = string.Empty;
        public bool EnablePromptFlow { get; set; }
        public bool EnableContentSafety { get; set; }
        public bool EnableFineTuning { get; set; }
        public int DefaultDeploymentCapacity { get; set; }
    }

    public class AzureMLConfig
    {
        public string WorkspaceName { get; set; } = string.Empty;
        public string ComputeType { get; set; } = string.Empty;
        public string InstanceType { get; set; } = string.Empty;
        public int MinInstances { get; set; }
        public int MaxInstances { get; set; }
        public bool AutoScalingEnabled { get; set; }
    }

    public class FabricConfig
    {
        public string WorkspaceName { get; set; } = string.Empty;
        public string LakehouseName { get; set; } = string.Empty;
        public bool EnableRealtimeAnalytics { get; set; }
        public bool EnablePowerBI { get; set; }
    }
}
