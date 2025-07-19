using KoreNet.API.Handlers;
using KoreNet.API.Services;
using Common.Fabric;
using Fabric.Data;
using Fabric.Data.Protos;
using Grpc.Net.Client;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using Microsoft.AspNetCore.RateLimiting;
using System.Threading.RateLimiting;
using Microsoft.OpenApi.Models;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddApplicationInsightsTelemetry();

builder.Services.AddCommonFabric(builder.Configuration);
builder.Services.AddFabricData(builder.Configuration);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new OpenApiInfo 
    { 
        Title = "KoreNet API", 
        Version = "v1",
        Description = "Comprehensive KoreNet Enterprise API with Open Banking, Vault Management, and Multi-Signature Operations",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Support",
            Email = "support@korenet.cloud",
            Url = new Uri("https://korenet.cloud")
        }
    });
    
    c.SwaggerDoc("openbanking", new OpenApiInfo 
    { 
        Title = "KoreNet Open Banking API", 
        Version = "v1",
        Description = "Open Banking API with regional compliance (PSD2, CMA9, CDR) and settlement message relay",
        Contact = new OpenApiContact
        {
            Name = "KoreNet Open Banking Support",
            Email = "openbanking@korenet.cloud",
            Url = new Uri("https://openbanking.korenet.cloud")
        }
    });

    c.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Description = "JWT Authorization header using the Bearer scheme. Example: \"Authorization: Bearer {token}\"",
        Name = "Authorization",
        In = ParameterLocation.Header,
        Type = SecuritySchemeType.ApiKey,
        Scheme = "Bearer"
    });

    c.AddSecurityRequirement(new OpenApiSecurityRequirement()
    {
        {
            new OpenApiSecurityScheme
            {
                Reference = new OpenApiReference
                {
                    Type = ReferenceType.SecurityScheme,
                    Id = "Bearer"
                },
                Scheme = "oauth2",
                Name = "Bearer",
                In = ParameterLocation.Header,
            },
            new List<string>()
        }
    });

    c.TagActionsBy(api =>
    {
        if (api.ActionDescriptor.RouteValues["controller"] == "OpenBanking")
            return new[] { "Open Banking" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Transfer")
            return new[] { "Transfers" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Vault")
            return new[] { "Vault Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Approval")
            return new[] { "DAO Approval Workflow" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Onboarding")
            return new[] { "User Onboarding" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Identity")
            return new[] { "Identity Management" };
        if (api.ActionDescriptor.RouteValues["controller"] == "Morrison")
            return new[] { "Morrison Card Issuance" };
        if (api.ActionDescriptor.RouteValues["controller"] == "KoreNow")
            return new[] { "KoreNow Global Patch 7777" };
        
        return new[] { api.ActionDescriptor.RouteValues["controller"] ?? "Default" };
    });
});

builder.Services.AddScoped<IVaultHandler, VaultHandler>();
builder.Services.AddScoped<IIdentityHandler, IdentityHandler>();
builder.Services.AddScoped<IMorrisonHandler, MorrisonHandler>();
builder.Services.AddScoped<ITransferHandler, TransferHandler>();
builder.Services.AddScoped<ICallableBondCertificateService, CallableBondCertificateService>();
builder.Services.AddScoped<KoreNet.API.Services.IApprovalWorkflowService, KoreNet.API.Services.ApprovalWorkflowService>();
builder.Services.AddScoped<KoreNet.API.Services.ISignatureValidationService, KoreNet.API.Services.SignatureValidationService>();
builder.Services.AddScoped<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IProductionBlockchainService, KoreNet.API.Services.ProductionBlockchainService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IEthereumValidatorService, KoreChain.Validators.Services.EthereumValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ITronValidatorService, KoreChain.Validators.Services.TronValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinValidatorService, KoreChain.Validators.Services.BitcoinValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IFantomValidatorService, KoreChain.Validators.Services.FantomValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ICronosValidatorService, KoreChain.Validators.Services.CronosValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMoonbeamValidatorService, KoreChain.Validators.Services.MoonbeamValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IOptimismValidatorService, KoreChain.Validators.Services.OptimismValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMoonriverValidatorService, KoreChain.Validators.Services.MoonriverValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IHarmonyValidatorService, KoreChain.Validators.Services.HarmonyValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ICeloValidatorService, KoreChain.Validators.Services.CeloValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IAuroraValidatorService, KoreChain.Validators.Services.AuroraValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IEvmosValidatorService, KoreChain.Validators.Services.EvmosValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IKavaValidatorService, KoreChain.Validators.Services.KavaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMetisValidatorService, KoreChain.Validators.Services.MetisValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBobaValidatorService, KoreChain.Validators.Services.BobaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBaseValidatorService, KoreChain.Validators.Services.BaseValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ILineaValidatorService, KoreChain.Validators.Services.LineaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IScrollValidatorService, KoreChain.Validators.Services.ScrollValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IZkSyncEraValidatorService, KoreChain.Validators.Services.ZkSyncEraValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IPolygonZkEvmValidatorService, KoreChain.Validators.Services.PolygonZkEvmValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IArbitrumNovaValidatorService, KoreChain.Validators.Services.ArbitrumNovaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMantleValidatorService, KoreChain.Validators.Services.MantleValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBlastValidatorService, KoreChain.Validators.Services.BlastValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IModeValidatorService, KoreChain.Validators.Services.ModeValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IFraxValidatorService, KoreChain.Validators.Services.FraxValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ILiskValidatorService, KoreChain.Validators.Services.LiskValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ITaikoValidatorService, KoreChain.Validators.Services.TaikoValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IImmutableXValidatorService, KoreChain.Validators.Services.ImmutableXValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IGnosisValidatorService, KoreChain.Validators.Services.GnosisValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IKlaytnValidatorService, KoreChain.Validators.Services.KlaytnValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IOasisValidatorService, KoreChain.Validators.Services.OasisValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IFuseValidatorService, KoreChain.Validators.Services.FuseValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ISolanaValidatorService, KoreChain.Validators.Services.SolanaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ICardanoValidatorService, KoreChain.Validators.Services.CardanoValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IPolkadotValidatorService, KoreChain.Validators.Services.PolkadotValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ICosmosValidatorService, KoreChain.Validators.Services.CosmosValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.INearValidatorService, KoreChain.Validators.Services.NearValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IAptosValidatorService, KoreChain.Validators.Services.AptosValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ITerraValidatorService, KoreChain.Validators.Services.TerraValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IAlgorandValidatorService, KoreChain.Validators.Services.AlgorandValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ISuiValidatorService, KoreChain.Validators.Services.SuiValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IHederaValidatorService, KoreChain.Validators.Services.HederaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IStellarValidatorService, KoreChain.Validators.Services.StellarValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IRippleValidatorService, KoreChain.Validators.Services.RippleValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ILitecoinValidatorService, KoreChain.Validators.Services.LitecoinValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinCashValidatorService, KoreChain.Validators.Services.BitcoinCashValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IDogecoinValidatorService, KoreChain.Validators.Services.DogecoinValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IZcashValidatorService, KoreChain.Validators.Services.ZcashValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMoneroValidatorService, KoreChain.Validators.Services.MoneroValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IDashValidatorService, KoreChain.Validators.Services.DashValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IFilecoinValidatorService, KoreChain.Validators.Services.FilecoinValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IKusamaValidatorService, KoreChain.Validators.Services.KusamaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ITezosValidatorService, KoreChain.Validators.Services.TezosValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IFlowValidatorService, KoreChain.Validators.Services.FlowValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IElrondValidatorService, KoreChain.Validators.Services.ElrondValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IZilliqaValidatorService, KoreChain.Validators.Services.ZilliqaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IWavesValidatorService, KoreChain.Validators.Services.WavesValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.INeoValidatorService, KoreChain.Validators.Services.NeoValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IStarknetValidatorService, KoreChain.Validators.Services.StarknetValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ILoopringValidatorService, KoreChain.Validators.Services.LoopringValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IDyDxValidatorService, KoreChain.Validators.Services.DyDxValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IPolygonHermezValidatorService, KoreChain.Validators.Services.PolygonHermezValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IAztecValidatorService, KoreChain.Validators.Services.AztecValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IFuelValidatorService, KoreChain.Validators.Services.FuelValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ICartesiValidatorService, KoreChain.Validators.Services.CartesiValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ISkaleValidatorService, KoreChain.Validators.Services.SkaleValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMaticPlasmaValidatorService, KoreChain.Validators.Services.MaticPlasmaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IOmgNetworkValidatorService, KoreChain.Validators.Services.OmgNetworkValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IArbitrumOneValidatorService, KoreChain.Validators.Services.ArbitrumOneValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IOptimismMainnetValidatorService, KoreChain.Validators.Services.OptimismMainnetValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IPolygonPosValidatorService, KoreChain.Validators.Services.PolygonPosValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IXDaiValidatorService, KoreChain.Validators.Services.XDaiValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IRoninValidatorService, KoreChain.Validators.Services.RoninValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IInternetComputerValidatorService, KoreChain.Validators.Services.InternetComputerValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IThetaValidatorService, KoreChain.Validators.Services.ThetaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IVeChainValidatorService, KoreChain.Validators.Services.VeChainValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IIotaValidatorService, KoreChain.Validators.Services.IotaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IOntologyValidatorService, KoreChain.Validators.Services.OntologyValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IIconValidatorService, KoreChain.Validators.Services.IconValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IQtumValidatorService, KoreChain.Validators.Services.QtumValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IStratisValidatorService, KoreChain.Validators.Services.StratisValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ILiskL2ValidatorService, KoreChain.Validators.Services.LiskL2ValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IArkValidatorService, KoreChain.Validators.Services.ArkValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.INanoValidatorService, KoreChain.Validators.Services.NanoValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IMinaValidatorService, KoreChain.Validators.Services.MinaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IKadenaValidatorService, KoreChain.Validators.Services.KadenaValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.ISecretValidatorService, KoreChain.Validators.Services.SecretValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IInjectiveValidatorService, KoreChain.Validators.Services.InjectiveValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IOsmosisValidatorService, KoreChain.Validators.Services.OsmosisValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IThorchainValidatorService, KoreChain.Validators.Services.ThorchainValidatorService>();

// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinCoreValidatorService, KoreChain.Validators.Services.BitcoinCoreValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinCashValidatorService, KoreChain.Validators.Services.BitcoinCashValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinSVValidatorService, KoreChain.Validators.Services.BitcoinSVValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinGoldValidatorService, KoreChain.Validators.Services.BitcoinGoldValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinDiamondValidatorService, KoreChain.Validators.Services.BitcoinDiamondValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinPrivateValidatorService, KoreChain.Validators.Services.BitcoinPrivateValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinZValidatorService, KoreChain.Validators.Services.BitcoinZValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinAtomValidatorService, KoreChain.Validators.Services.BitcoinAtomValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinRhodiumValidatorService, KoreChain.Validators.Services.BitcoinRhodiumValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinInterestValidatorService, KoreChain.Validators.Services.BitcoinInterestValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinHDValidatorService, KoreChain.Validators.Services.BitcoinHDValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinXValidatorService, KoreChain.Validators.Services.BitcoinXValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinPlusValidatorService, KoreChain.Validators.Services.BitcoinPlusValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinDarkValidatorService, KoreChain.Validators.Services.BitcoinDarkValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinFastValidatorService, KoreChain.Validators.Services.BitcoinFastValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinGreenValidatorService, KoreChain.Validators.Services.BitcoinGreenValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinRedValidatorService, KoreChain.Validators.Services.BitcoinRedValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinWhiteValidatorService, KoreChain.Validators.Services.BitcoinWhiteValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinBlueValidatorService, KoreChain.Validators.Services.BitcoinBlueValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinLightningValidatorService, KoreChain.Validators.Services.BitcoinLightningValidatorService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinSegwitValidatorService, KoreChain.Validators.Services.BitcoinSegwitValidatorService>();

// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinNodeService, KoreChain.Validators.Services.BitcoinNodeService>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IBitcoinBridgeService, KoreChain.Validators.Services.IBitcoinBridgeService>();


builder.Services.AddScoped<KoreNet.API.Controllers.AutoApprovalController>();
// builder.Services.AddScoped<KoreChain.Validators.Services.IValidatorCoordinatorService, KoreChain.Validators.Services.ValidatorCoordinatorService>();
builder.Services.AddScoped<LICK.Module.Services.LiquidityService>();
builder.Services.AddScoped<Stablecoin.Module.Services.StablecoinService>();
builder.Services.AddScoped<Common.Fabric.Security.IEncryptionService, Common.Fabric.Security.EncryptionService>();
builder.Services.AddScoped<Common.Fabric.Audit.IAuditTrail, Common.Fabric.Audit.AuditTrail>();

builder.Services.AddScoped<KoreNet.API.Services.IOpenBankingService, KoreNet.API.Services.OpenBankingService>();
builder.Services.AddScoped<KoreNet.API.Services.IRegionalComplianceService, KoreNet.API.Services.RegionalComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.ISettlementRelayService, KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddScoped<KoreNet.API.Services.IBarclaysQuantumService, KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddScoped<KoreNet.API.Services.IWiseRoutingService, KoreNet.API.Services.WiseRoutingService>();
builder.Services.AddHttpClient<KoreNet.API.Services.SettlementRelayService>();
builder.Services.AddHttpClient<KoreNet.API.Services.BarclaysQuantumService>();
builder.Services.AddScoped<KoreNet.API.Services.IAbsaApiService, KoreNet.API.Services.AbsaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AbsaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowGlobalPatchService, KoreNet.API.Services.KoreNowGlobalPatchService>();
builder.Services.AddScoped<Common.Fabric.Services.IDeploymentConfigurationService, Common.Fabric.Services.DeploymentConfigurationService>();
builder.Services.AddScoped<KoreNet.API.Services.IVaultSetupIntegrationService, KoreNet.API.Services.VaultSetupIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreNowApiIntegrationService, KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreNowApiIntegrationService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreIdComplianceService, KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreIdComplianceService>();
builder.Services.AddScoped<KoreNet.API.Services.IKoreVaultSecurityService, KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddHttpClient<KoreNet.API.Services.KoreVaultSecurityService>();
builder.Services.AddScoped<KoreNet.API.Services.INedbankApiService, KoreNet.API.Services.NedbankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.NedbankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ITymebankApiService, KoreNet.API.Services.TymebankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.TymebankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IAfricanBankApiService, KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.AfricanBankApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IIthalaApiService, KoreNet.API.Services.IthalaApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.IthalaApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IFnbApiService, KoreNet.API.Services.FnbApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.FnbApiService>();
builder.Services.AddScoped<KoreNet.API.Services.ICapitecApiService, KoreNet.API.Services.CapitecApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.CapitecApiService>();
builder.Services.AddScoped<KoreNet.API.Services.IStanlibApiService, KoreNet.API.Services.StanlibApiService>();
builder.Services.AddHttpClient<KoreNet.API.Services.StanlibApiService>();

builder.Services.AddScoped(provider =>
{
    var channel = GrpcChannel.ForAddress("https://localhost:5001");
    return new FabricData.FabricDataClient(channel);
});

builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        var jwtSecret = builder.Configuration["JWT:SecretKey"] ?? "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade";
        byte[] keyBytes;
        
        Console.WriteLine($"JWT: Raw secret from config: {jwtSecret}");
        
        try
        {
            var decodedSecret = Convert.FromBase64String(jwtSecret);
            var secretString = Encoding.UTF8.GetString(decodedSecret);
            Console.WriteLine($"JWT: Decoded K8s secret: {secretString}");
            
            keyBytes = Convert.FromBase64String(secretString);
            Console.WriteLine($"JWT: Successfully decoded double base64 secret, final length: {keyBytes.Length} bytes");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"JWT: Failed to decode double base64, trying single decode: {ex.Message}");
            try
            {
                keyBytes = Convert.FromBase64String(jwtSecret);
                Console.WriteLine($"JWT: Successfully decoded single base64 secret, length: {keyBytes.Length} bytes");
            }
            catch (Exception ex2)
            {
                Console.WriteLine($"JWT: Failed to decode base64, using UTF8: {ex2.Message}");
                keyBytes = Encoding.UTF8.GetBytes(jwtSecret);
                Console.WriteLine($"JWT: Using UTF8 secret, length: {keyBytes.Length} bytes");
            }
        }
        
        if (keyBytes.Length != 16 && keyBytes.Length != 24 && keyBytes.Length != 32)
        {
            Console.WriteLine($"JWT: Invalid key size {keyBytes.Length}, using SHA256 hash");
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            keyBytes = sha256.ComputeHash(keyBytes);
            Console.WriteLine($"JWT: Final key size after SHA256: {keyBytes.Length} bytes");
        }
        
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new SymmetricSecurityKey(keyBytes),
            ValidateIssuer = true,
            ValidIssuer = builder.Configuration["JWT:Issuer"] ?? "korenet.cloud",
            ValidateAudience = true,
            ValidAudience = builder.Configuration["JWT:Audience"] ?? "api.korenet.cloud",
            ValidateLifetime = true,
            ClockSkew = TimeSpan.FromMinutes(5)
        };
        
        Console.WriteLine($"JWT: Configuration complete - Issuer: {options.TokenValidationParameters.ValidIssuer}, Audience: {options.TokenValidationParameters.ValidAudience}");
    });

builder.Services.AddRateLimiter(options =>
{
    options.AddFixedWindowLimiter("ApiPolicy", limiterOptions =>
    {
        limiterOptions.PermitLimit = 100;
        limiterOptions.Window = TimeSpan.FromMinutes(1);
        limiterOptions.QueueProcessingOrder = QueueProcessingOrder.OldestFirst;
        limiterOptions.QueueLimit = 10;
    });
});

builder.WebHost.UseUrls("http://0.0.0.0:80");

var app = builder.Build();

app.UseSwagger(c =>
{
    c.RouteTemplate = "swagger/{documentName}/swagger.json";
});

app.UseSwaggerUI(c =>
{
    c.SwaggerEndpoint("/swagger/v1/swagger.json", "KoreNet API v1");
    c.SwaggerEndpoint("/swagger/openbanking/swagger.json", "KoreNet Open Banking API v1");
    c.RoutePrefix = "swagger";
    c.DocumentTitle = "KoreNet Enterprise API Documentation";
    c.DefaultModelsExpandDepth(-1);
    c.DocExpansion(Swashbuckle.AspNetCore.SwaggerUI.DocExpansion.None);
    c.EnableDeepLinking();
    c.DisplayRequestDuration();
});

app.UseHttpsRedirection();
app.UseRateLimiter();
app.UseAuthentication();
app.UseAuthorization();

app.MapControllers().RequireRateLimiting("ApiPolicy");

app.MapPost("/api/open-banking/webhooks/settlement", async (HttpContext context) =>
{
    context.Items["SkipAuth"] = true;
    await context.Response.WriteAsync("Webhook endpoint - authentication bypassed");
}).AllowAnonymous();

app.MapPost("/api/pacs/webhook", async (HttpContext context) =>
{
    context.Items["SkipAuth"] = true;
    await context.Response.WriteAsync("PACS webhook endpoint - authentication bypassed");
}).AllowAnonymous();

app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    timestamp = DateTime.UtcNow,
    version = "1.0.0",
    environment = app.Environment.EnvironmentName
}));

app.MapGet("/health/ready", () => Results.Ok(new { 
    status = "ready", 
    timestamp = DateTime.UtcNow 
}));

app.MapGet("/health/live", () => Results.Ok(new { 
    status = "live", 
    timestamp = DateTime.UtcNow 
}));

app.MapGet("/api/info", () => Results.Ok(new {
    service = "KoreNet.API",
    version = "1.0.0",
    domains = new[] { "hooks.korenet.cloud", "api.korenet.cloud" },
    timestamp = DateTime.UtcNow
}));

app.MapGet("/api/test-auth", () => Results.Ok(new {
    message = "Test endpoint - no auth required",
    timestamp = DateTime.UtcNow,
    jwtConfig = new {
        issuer = "korenet.cloud",
        audience = "api.korenet.cloud",
        secretKeyLength = "KoreNet-Default-Secret-Key-2024-Enterprise".Length
    }
}));

app.Run();
