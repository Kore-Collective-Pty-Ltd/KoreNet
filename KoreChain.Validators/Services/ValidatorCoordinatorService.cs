using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using KoreChain.Validators.Types;

namespace KoreChain.Validators.Services
{
    public interface IValidatorCoordinatorService
    {
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount, string currency);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount);
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string blockchain, string txHash);
        Task<ValidatorHealthStatus> GetValidatorHealthAsync();
        Task<KoreChain.Validators.Types.ValidatorTransactionResult> ExecuteBlockchainTransactionAsync(string network, string toAddress, double amount, string currency);
        Task<bool> AreValidatorsHealthyAsync();
    }

    public class ValidatorCoordinatorService : IValidatorCoordinatorService
    {
        private readonly IEthereumValidatorService _ethereumValidator;
        private readonly ITronValidatorService _tronValidator;
        private readonly IBitcoinValidatorService _bitcoinValidator;
        private readonly IPolygonValidatorService _polygonValidator;
        private readonly IBscValidatorService _bscValidator;
        private readonly IAvalancheValidatorService _avalancheValidator;
        private readonly IArbitrumValidatorService _arbitrumValidator;
        private readonly IFantomValidatorService _fantomValidator;
        private readonly ICronosValidatorService _cronosValidator;
        private readonly IMoonbeamValidatorService _moonbeamValidator;
        private readonly IOptimismValidatorService _optimismValidator;
        private readonly IMoonriverValidatorService _moonriverValidator;
        private readonly IHarmonyValidatorService _harmonyValidator;
        private readonly ICeloValidatorService _celoValidator;
        private readonly IAuroraValidatorService _auroraValidator;
        private readonly IEvmosValidatorService _evmosValidator;
        private readonly IKavaValidatorService _kavaValidator;
        private readonly IMetisValidatorService _metisValidator;
        private readonly IBobaValidatorService _bobaValidator;
        private readonly IBaseValidatorService _baseValidator;
        private readonly ILineaValidatorService _lineaValidator;
        private readonly IScrollValidatorService _scrollValidator;
        private readonly IZkSyncEraValidatorService _zkSyncEraValidator;
        private readonly IPolygonZkEvmValidatorService _polygonZkEvmValidator;
        private readonly IArbitrumNovaValidatorService _arbitrumNovaValidator;
        private readonly IMantleValidatorService _mantleValidator;
        private readonly IBlastValidatorService _blastValidator;
        private readonly IModeValidatorService _modeValidator;
        private readonly IFraxValidatorService _fraxValidator;
        private readonly ILiskValidatorService _liskValidator;
        private readonly ITaikoValidatorService _taikoValidator;
        private readonly IImmutableXValidatorService _immutableXValidator;
        private readonly IGnosisValidatorService _gnosisValidator;
        private readonly IKlaytnValidatorService _klaytnValidator;
        private readonly IOasisValidatorService _oasisValidator;
        private readonly IFuseValidatorService _fuseValidator;
        private readonly ISolanaValidatorService _solanaValidator;
        private readonly ICardanoValidatorService _cardanoValidator;
        private readonly IPolkadotValidatorService _polkadotValidator;
        private readonly ICosmosValidatorService _cosmosValidator;
        private readonly INearValidatorService _nearValidator;
        private readonly IAptosValidatorService _aptosValidator;
        private readonly ITerraValidatorService _terraValidator;
        private readonly IAlgorandValidatorService _algorandValidator;
        private readonly ISuiValidatorService _suiValidator;
        private readonly IHederaValidatorService _hederaValidator;
        private readonly IStellarValidatorService _stellarValidator;
        private readonly IRippleValidatorService _rippleValidator;
        private readonly ILitecoinValidatorService _litecoinValidator;
        private readonly IBitcoinCashValidatorService _bitcoinCashValidator;
        private readonly IDogecoinValidatorService _dogecoinValidator;
        private readonly IZcashValidatorService _zcashValidator;
        private readonly IMoneroValidatorService _moneroValidator;
        private readonly IDashValidatorService _dashValidator;
        private readonly IFilecoinValidatorService _filecoinValidator;
        private readonly IKusamaValidatorService _kusamaValidator;
        private readonly ITezosValidatorService _tezosValidator;
        private readonly IFlowValidatorService _flowValidator;
        private readonly IElrondValidatorService _elrondValidator;
        private readonly IZilliqaValidatorService _zilliqaValidator;
        private readonly IWavesValidatorService _wavesValidator;
        private readonly INeoValidatorService _neoValidator;
        private readonly IStarknetValidatorService _starknetValidator;
        private readonly ILoopringValidatorService _loopringValidator;
        private readonly IDyDxValidatorService _dyDxValidator;
        private readonly IPolygonHermezValidatorService _polygonHermezValidator;
        private readonly IAztecValidatorService _aztecValidator;
        private readonly IFuelValidatorService _fuelValidator;
        private readonly ICartesiValidatorService _cartesiValidator;
        private readonly ISkaleValidatorService _skaleValidator;
        private readonly IMaticPlasmaValidatorService _maticPlasmaValidator;
        private readonly IOmgNetworkValidatorService _omgNetworkValidator;
        private readonly IArbitrumOneValidatorService _arbitrumOneValidator;
        private readonly IOptimismMainnetValidatorService _optimismMainnetValidator;
        private readonly IPolygonPosValidatorService _polygonPosValidator;
        private readonly IXDaiValidatorService _xDaiValidator;
        private readonly IRoninValidatorService _roninValidator;
        private readonly IInternetComputerValidatorService _internetComputerValidator;
        private readonly IThetaValidatorService _thetaValidator;
        private readonly IVeChainValidatorService _veChainValidator;
        private readonly IIotaValidatorService _iotaValidator;
        private readonly IOntologyValidatorService _ontologyValidator;
        private readonly IIconValidatorService _iconValidator;
        private readonly IQtumValidatorService _qtumValidator;
        private readonly IStratisValidatorService _stratisValidator;
        private readonly ILiskL2ValidatorService _liskL2Validator;
        private readonly IArkValidatorService _arkValidator;
        private readonly INanoValidatorService _nanoValidator;
        private readonly IMinaValidatorService _minaValidator;
        private readonly IKadenaValidatorService _kadenaValidator;
        private readonly ISecretValidatorService _secretValidator;
        private readonly IInjectiveValidatorService _injectiveValidator;
        private readonly IOsmosisValidatorService _osmosisValidator;
        private readonly IThorchainValidatorService _thorchainValidator;

        private readonly IBitcoinCoreValidatorService _bitcoinCoreValidator;
        private readonly IBitcoinSVValidatorService _bitcoinSVValidator;
        private readonly IBitcoinGoldValidatorService _bitcoinGoldValidator;
        private readonly IBitcoinDiamondValidatorService _bitcoinDiamondValidator;
        private readonly IBitcoinPrivateValidatorService _bitcoinPrivateValidator;
        private readonly IBitcoinZValidatorService _bitcoinZValidator;
        private readonly IBitcoinAtomValidatorService _bitcoinAtomValidator;
        private readonly IBitcoinRhodiumValidatorService _bitcoinRhodiumValidator;
        private readonly IBitcoinInterestValidatorService _bitcoinInterestValidator;
        private readonly IBitcoinHDValidatorService _bitcoinHDValidator;
        private readonly IBitcoinXValidatorService _bitcoinXValidator;
        private readonly IBitcoinPlusValidatorService _bitcoinPlusValidator;
        private readonly IBitcoinDarkValidatorService _bitcoinDarkValidator;
        private readonly IBitcoinFastValidatorService _bitcoinFastValidator;
        private readonly IBitcoinGreenValidatorService _bitcoinGreenValidator;
        private readonly IBitcoinRedValidatorService _bitcoinRedValidator;
        private readonly IBitcoinWhiteValidatorService _bitcoinWhiteValidator;
        private readonly IBitcoinBlueValidatorService _bitcoinBlueValidator;
        private readonly IBitcoinLightningValidatorService _bitcoinLightningValidator;
        private readonly IBitcoinSegwitValidatorService _bitcoinSegwitValidator;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;

        public ValidatorCoordinatorService(
            IEthereumValidatorService ethereumValidator,
            ITronValidatorService tronValidator,
            IBitcoinValidatorService bitcoinValidator,
            IPolygonValidatorService polygonValidator,
            IBscValidatorService bscValidator,
            IAvalancheValidatorService avalancheValidator,
            IArbitrumValidatorService arbitrumValidator,
            IFantomValidatorService fantomValidator,
            ICronosValidatorService cronosValidator,
            IMoonbeamValidatorService moonbeamValidator,
            IOptimismValidatorService optimismValidator,
            IMoonriverValidatorService moonriverValidator,
            IHarmonyValidatorService harmonyValidator,
            ICeloValidatorService celoValidator,
            IAuroraValidatorService auroraValidator,
            IEvmosValidatorService evmosValidator,
            IKavaValidatorService kavaValidator,
            IMetisValidatorService metisValidator,
            IBobaValidatorService bobaValidator,
            IBaseValidatorService baseValidator,
            ILineaValidatorService lineaValidator,
            IScrollValidatorService scrollValidator,
            IZkSyncEraValidatorService zkSyncEraValidator,
            IPolygonZkEvmValidatorService polygonZkEvmValidator,
            IArbitrumNovaValidatorService arbitrumNovaValidator,
            IMantleValidatorService mantleValidator,
            IBlastValidatorService blastValidator,
            IModeValidatorService modeValidator,
            IFraxValidatorService fraxValidator,
            ILiskValidatorService liskValidator,
            ITaikoValidatorService taikoValidator,
            IImmutableXValidatorService immutableXValidator,
            IGnosisValidatorService gnosisValidator,
            IKlaytnValidatorService klaytnValidator,
            IOasisValidatorService oasisValidator,
            IFuseValidatorService fuseValidator,
            ISolanaValidatorService solanaValidator,
            ICardanoValidatorService cardanoValidator,
            IPolkadotValidatorService polkadotValidator,
            ICosmosValidatorService cosmosValidator,
            INearValidatorService nearValidator,
            IAptosValidatorService aptosValidator,
            ITerraValidatorService terraValidator,
            IAlgorandValidatorService algorandValidator,
            ISuiValidatorService suiValidator,
            IHederaValidatorService hederaValidator,
            IStellarValidatorService stellarValidator,
            IRippleValidatorService rippleValidator,
            ILitecoinValidatorService litecoinValidator,
            IBitcoinCashValidatorService bitcoinCashValidator,
            IDogecoinValidatorService dogecoinValidator,
            IZcashValidatorService zcashValidator,
            IMoneroValidatorService moneroValidator,
            IDashValidatorService dashValidator,
            IFilecoinValidatorService filecoinValidator,
            IKusamaValidatorService kusamaValidator,
            ITezosValidatorService tezosValidator,
            IFlowValidatorService flowValidator,
            IElrondValidatorService elrondValidator,
            IZilliqaValidatorService zilliqaValidator,
            IWavesValidatorService wavesValidator,
            INeoValidatorService neoValidator,
            IStarknetValidatorService starknetValidator,
            ILoopringValidatorService loopringValidator,
            IDyDxValidatorService dyDxValidator,
            IPolygonHermezValidatorService polygonHermezValidator,
            IAztecValidatorService aztecValidator,
            IFuelValidatorService fuelValidator,
            ICartesiValidatorService cartesiValidator,
            ISkaleValidatorService skaleValidator,
            IMaticPlasmaValidatorService maticPlasmaValidator,
            IOmgNetworkValidatorService omgNetworkValidator,
            IArbitrumOneValidatorService arbitrumOneValidator,
            IOptimismMainnetValidatorService optimismMainnetValidator,
            IPolygonPosValidatorService polygonPosValidator,
            IXDaiValidatorService xDaiValidator,
            IRoninValidatorService roninValidator,
            IInternetComputerValidatorService internetComputerValidator,
            IThetaValidatorService thetaValidator,
            IVeChainValidatorService veChainValidator,
            IIotaValidatorService iotaValidator,
            IOntologyValidatorService ontologyValidator,
            IIconValidatorService iconValidator,
            IQtumValidatorService qtumValidator,
            IStratisValidatorService stratisValidator,
            ILiskL2ValidatorService liskL2Validator,
            IArkValidatorService arkValidator,
            INanoValidatorService nanoValidator,
            IMinaValidatorService minaValidator,
            IKadenaValidatorService kadenaValidator,
            ISecretValidatorService secretValidator,
            IInjectiveValidatorService injectiveValidator,
            IOsmosisValidatorService osmosisValidator,
            IThorchainValidatorService thorchainValidator,
            IBitcoinCoreValidatorService bitcoinCoreValidator,
            IBitcoinSVValidatorService bitcoinSVValidator,
            IBitcoinGoldValidatorService bitcoinGoldValidator,
            IBitcoinDiamondValidatorService bitcoinDiamondValidator,
            IBitcoinPrivateValidatorService bitcoinPrivateValidator,
            IBitcoinZValidatorService bitcoinZValidator,
            IBitcoinAtomValidatorService bitcoinAtomValidator,
            IBitcoinRhodiumValidatorService bitcoinRhodiumValidator,
            IBitcoinInterestValidatorService bitcoinInterestValidator,
            IBitcoinHDValidatorService bitcoinHDValidator,
            IBitcoinXValidatorService bitcoinXValidator,
            IBitcoinPlusValidatorService bitcoinPlusValidator,
            IBitcoinDarkValidatorService bitcoinDarkValidator,
            IBitcoinFastValidatorService bitcoinFastValidator,
            IBitcoinGreenValidatorService bitcoinGreenValidator,
            IBitcoinRedValidatorService bitcoinRedValidator,
            IBitcoinWhiteValidatorService bitcoinWhiteValidator,
            IBitcoinBlueValidatorService bitcoinBlueValidator,
            IBitcoinLightningValidatorService bitcoinLightningValidator,
            IBitcoinSegwitValidatorService bitcoinSegwitValidator,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _ethereumValidator = ethereumValidator;
            _tronValidator = tronValidator;
            _bitcoinValidator = bitcoinValidator;
            _polygonValidator = polygonValidator;
            _bscValidator = bscValidator;
            _avalancheValidator = avalancheValidator;
            _arbitrumValidator = arbitrumValidator;
            _fantomValidator = fantomValidator;
            _cronosValidator = cronosValidator;
            _moonbeamValidator = moonbeamValidator;
            _optimismValidator = optimismValidator;
            _moonriverValidator = moonriverValidator;
            _harmonyValidator = harmonyValidator;
            _celoValidator = celoValidator;
            _auroraValidator = auroraValidator;
            _evmosValidator = evmosValidator;
            _kavaValidator = kavaValidator;
            _metisValidator = metisValidator;
            _bobaValidator = bobaValidator;
            _baseValidator = baseValidator;
            _lineaValidator = lineaValidator;
            _scrollValidator = scrollValidator;
            _zkSyncEraValidator = zkSyncEraValidator;
            _polygonZkEvmValidator = polygonZkEvmValidator;
            _arbitrumNovaValidator = arbitrumNovaValidator;
            _mantleValidator = mantleValidator;
            _blastValidator = blastValidator;
            _modeValidator = modeValidator;
            _fraxValidator = fraxValidator;
            _liskValidator = liskValidator;
            _taikoValidator = taikoValidator;
            _immutableXValidator = immutableXValidator;
            _gnosisValidator = gnosisValidator;
            _klaytnValidator = klaytnValidator;
            _oasisValidator = oasisValidator;
            _fuseValidator = fuseValidator;
            _solanaValidator = solanaValidator;
            _cardanoValidator = cardanoValidator;
            _polkadotValidator = polkadotValidator;
            _cosmosValidator = cosmosValidator;
            _nearValidator = nearValidator;
            _aptosValidator = aptosValidator;
            _terraValidator = terraValidator;
            _algorandValidator = algorandValidator;
            _suiValidator = suiValidator;
            _hederaValidator = hederaValidator;
            _stellarValidator = stellarValidator;
            _rippleValidator = rippleValidator;
            _litecoinValidator = litecoinValidator;
            _bitcoinCashValidator = bitcoinCashValidator;
            _dogecoinValidator = dogecoinValidator;
            _zcashValidator = zcashValidator;
            _moneroValidator = moneroValidator;
            _dashValidator = dashValidator;
            _filecoinValidator = filecoinValidator;
            _kusamaValidator = kusamaValidator;
            _tezosValidator = tezosValidator;
            _flowValidator = flowValidator;
            _elrondValidator = elrondValidator;
            _zilliqaValidator = zilliqaValidator;
            _wavesValidator = wavesValidator;
            _neoValidator = neoValidator;
            _starknetValidator = starknetValidator;
            _loopringValidator = loopringValidator;
            _dyDxValidator = dyDxValidator;
            _polygonHermezValidator = polygonHermezValidator;
            _aztecValidator = aztecValidator;
            _fuelValidator = fuelValidator;
            _cartesiValidator = cartesiValidator;
            _skaleValidator = skaleValidator;
            _maticPlasmaValidator = maticPlasmaValidator;
            _omgNetworkValidator = omgNetworkValidator;
            _arbitrumOneValidator = arbitrumOneValidator;
            _optimismMainnetValidator = optimismMainnetValidator;
            _polygonPosValidator = polygonPosValidator;
            _xDaiValidator = xDaiValidator;
            _roninValidator = roninValidator;
            _internetComputerValidator = internetComputerValidator;
            _thetaValidator = thetaValidator;
            _veChainValidator = veChainValidator;
            _iotaValidator = iotaValidator;
            _ontologyValidator = ontologyValidator;
            _iconValidator = iconValidator;
            _qtumValidator = qtumValidator;
            _stratisValidator = stratisValidator;
            _liskL2Validator = liskL2Validator;
            _arkValidator = arkValidator;
            _nanoValidator = nanoValidator;
            _minaValidator = minaValidator;
            _kadenaValidator = kadenaValidator;
            _secretValidator = secretValidator;
            _injectiveValidator = injectiveValidator;
            _osmosisValidator = osmosisValidator;
            _thorchainValidator = thorchainValidator;
            _bitcoinCoreValidator = bitcoinCoreValidator;
            _bitcoinSVValidator = bitcoinSVValidator;
            _bitcoinGoldValidator = bitcoinGoldValidator;
            _bitcoinDiamondValidator = bitcoinDiamondValidator;
            _bitcoinPrivateValidator = bitcoinPrivateValidator;
            _bitcoinZValidator = bitcoinZValidator;
            _bitcoinAtomValidator = bitcoinAtomValidator;
            _bitcoinRhodiumValidator = bitcoinRhodiumValidator;
            _bitcoinInterestValidator = bitcoinInterestValidator;
            _bitcoinHDValidator = bitcoinHDValidator;
            _bitcoinXValidator = bitcoinXValidator;
            _bitcoinPlusValidator = bitcoinPlusValidator;
            _bitcoinDarkValidator = bitcoinDarkValidator;
            _bitcoinFastValidator = bitcoinFastValidator;
            _bitcoinGreenValidator = bitcoinGreenValidator;
            _bitcoinRedValidator = bitcoinRedValidator;
            _bitcoinWhiteValidator = bitcoinWhiteValidator;
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount, string currency)
        {
            try
            {
                KoreChain.Validators.Types.ValidatorTransactionResult result = null;

                switch (blockchain.ToLower())
                {
                    case "ethereum":
                    case "eth":
                        result = await _ethereumValidator.CreateEthereumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "tron":
                    case "trx":
                        result = await _tronValidator.CreateTronTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bitcoin":
                    case "btc":
                        result = await _bitcoinValidator.CreateBitcoinTransactionAsync(toAddress, amount, currency);
                        break;
                    default:
                        result = new KoreChain.Validators.Types.ValidatorTransactionResult
                        {
                            Success = false,
                            Error = $"Unsupported blockchain: {blockchain}",
                            TransactionHash = string.Empty
                        };
                        break;
                }

                return result;
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ExecuteBlockchainTransactionAsync(string network, string toAddress, double amount, string currency)
        {
            try
            {
                KoreChain.Validators.Types.ValidatorTransactionResult result;

                switch (network.ToLower())
                {
                    case "ethereum":
                    case "eth":
                        result = await _ethereumValidator.CreateEthereumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "tron":
                    case "trx":
                        result = await _tronValidator.CreateTronTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bitcoin":
                    case "btc":
                        result = await _bitcoinValidator.CreateBitcoinTransactionAsync(toAddress, amount, currency);
                        break;
                    case "fantom":
                    case "ftm":
                        result = await _fantomValidator.CreateFantomTransactionAsync(toAddress, amount, currency);
                        break;
                    case "cronos":
                    case "cro":
                        result = await _cronosValidator.CreateCronosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "moonbeam":
                    case "glmr":
                        result = await _moonbeamValidator.CreateMoonbeamTransactionAsync(toAddress, amount, currency);
                        break;
                    case "optimism":
                    case "op":
                        result = await _optimismValidator.CreateOptimismTransactionAsync(toAddress, amount, currency);
                        break;
                    case "moonriver":
                    case "movr":
                        result = await _moonriverValidator.CreateMoonriverTransactionAsync(toAddress, amount, currency);
                        break;
                    case "harmony":
                    case "one":
                        result = await _harmonyValidator.CreateHarmonyTransactionAsync(toAddress, amount, currency);
                        break;
                    case "celo":
                        result = await _celoValidator.CreateCeloTransactionAsync(toAddress, amount, currency);
                        break;
                    case "aurora":
                        result = await _auroraValidator.CreateAuroraTransactionAsync(toAddress, amount, currency);
                        break;
                    case "evmos":
                        result = await _evmosValidator.CreateEvmosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "kava":
                        result = await _kavaValidator.CreateKavaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "metis":
                        result = await _metisValidator.CreateMetisTransactionAsync(toAddress, amount, currency);
                        break;
                    case "boba":
                        result = await _bobaValidator.CreateBobaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "base":
                        result = await _baseValidator.CreateBaseTransactionAsync(toAddress, amount, currency);
                        break;
                    case "linea":
                        result = await _lineaValidator.CreateLineaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "scroll":
                        result = await _scrollValidator.CreateScrollTransactionAsync(toAddress, amount, currency);
                        break;
                    case "zksyncera":
                    case "zksync":
                        result = await _zkSyncEraValidator.CreateZkSyncEraTransactionAsync(toAddress, amount, currency);
                        break;
                    case "polygonzkevm":
                    case "polygonzk":
                        result = await _polygonZkEvmValidator.CreatePolygonZkEvmTransactionAsync(toAddress, amount, currency);
                        break;
                    case "arbitrumnova":
                    case "arbnova":
                        result = await _arbitrumNovaValidator.CreateArbitrumNovaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "mantle":
                    case "mnt":
                        result = await _mantleValidator.CreateMantleTransactionAsync(toAddress, amount, currency);
                        break;
                    case "blast":
                        result = await _blastValidator.CreateBlastTransactionAsync(toAddress, amount, currency);
                        break;
                    case "mode":
                        result = await _modeValidator.CreateModeTransactionAsync(toAddress, amount, currency);
                        break;
                    case "frax":
                        result = await _fraxValidator.CreateFraxTransactionAsync(toAddress, amount, currency);
                        break;
                    case "lisk":
                    case "lsk":
                        result = await _liskValidator.CreateLiskTransactionAsync(toAddress, amount, currency);
                        break;
                    case "taiko":
                        result = await _taikoValidator.CreateTaikoTransactionAsync(toAddress, amount, currency);
                        break;
                    case "immutablex":
                    case "imx":
                        result = await _immutableXValidator.CreateImmutableXTransactionAsync(toAddress, amount, currency);
                        break;
                    case "gnosis":
                    case "gno":
                        result = await _gnosisValidator.CreateGnosisTransactionAsync(toAddress, amount, currency);
                        break;
                    case "klaytn":
                    case "klay":
                        result = await _klaytnValidator.CreateKlaytnTransactionAsync(toAddress, amount, currency);
                        break;
                    case "oasis":
                    case "rose":
                        result = await _oasisValidator.CreateOasisTransactionAsync(toAddress, amount, currency);
                        break;
                    case "fuse":
                        result = await _fuseValidator.CreateFuseTransactionAsync(toAddress, amount, currency);
                        break;
                    case "solana":
                    case "sol":
                        result = await _solanaValidator.CreateSolanaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "cardano":
                    case "ada":
                        result = await _cardanoValidator.CreateCardanoTransactionAsync(toAddress, amount, currency);
                        break;
                    case "polkadot":
                    case "dot":
                        result = await _polkadotValidator.CreatePolkadotTransactionAsync(toAddress, amount, currency);
                        break;
                    case "cosmos":
                    case "atom":
                        result = await _cosmosValidator.CreateCosmosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "near":
                        result = await _nearValidator.CreateNearTransactionAsync(toAddress, amount, currency);
                        break;
                    case "aptos":
                    case "apt":
                        result = await _aptosValidator.CreateAptosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "terra":
                    case "luna":
                        result = await _terraValidator.CreateTerraTransactionAsync(toAddress, amount, currency);
                        break;
                    case "algorand":
                    case "algo":
                        result = await _algorandValidator.CreateAlgorandTransactionAsync(toAddress, amount, currency);
                        break;
                    case "sui":
                        result = await _suiValidator.CreateSuiTransactionAsync(toAddress, amount, currency);
                        break;
                    case "hedera":
                    case "hbar":
                        result = await _hederaValidator.CreateHederaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "stellar":
                    case "xlm":
                        result = await _stellarValidator.CreateStellarTransactionAsync(toAddress, amount, currency);
                        break;
                    case "ripple":
                    case "xrp":
                        result = await _rippleValidator.CreateRippleTransactionAsync(toAddress, amount, currency);
                        break;
                    case "litecoin":
                    case "ltc":
                        result = await _litecoinValidator.CreateLitecoinTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bitcoincash":
                    case "bch":
                        result = await _bitcoinCashValidator.CreateBitcoinCashTransactionAsync(toAddress, amount);
                        break;
                    case "dogecoin":
                    case "doge":
                        result = await _dogecoinValidator.CreateDogecoinTransactionAsync(toAddress, amount, currency);
                        break;
                    case "zcash":
                    case "zec":
                        result = await _zcashValidator.CreateZcashTransactionAsync(toAddress, amount, currency);
                        break;
                    case "monero":
                    case "xmr":
                        result = await _moneroValidator.CreateMoneroTransactionAsync(toAddress, amount, currency);
                        break;
                    case "dash":
                        result = await _dashValidator.CreateDashTransactionAsync(toAddress, amount, currency);
                        break;
                    case "filecoin":
                    case "fil":
                        result = await _filecoinValidator.CreateFilecoinTransactionAsync(toAddress, amount, currency);
                        break;
                    case "kusama":
                    case "ksm":
                        result = await _kusamaValidator.CreateKusamaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "tezos":
                    case "xtz":
                        result = await _tezosValidator.CreateTezosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "flow":
                        result = await _flowValidator.CreateFlowTransactionAsync(toAddress, amount, currency);
                        break;
                    case "elrond":
                    case "egld":
                        result = await _elrondValidator.CreateElrondTransactionAsync(toAddress, amount, currency);
                        break;
                    case "zilliqa":
                    case "zil":
                        result = await _zilliqaValidator.CreateZilliqaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "waves":
                        result = await _wavesValidator.CreateWavesTransactionAsync(toAddress, amount, currency);
                        break;
                    case "neo":
                        result = await _neoValidator.CreateNeoTransactionAsync(toAddress, amount, currency);
                        break;
                    case "starknet":
                    case "strk":
                        result = await _starknetValidator.CreateStarknetTransactionAsync(toAddress, amount, currency);
                        break;
                    case "loopring":
                    case "lrc":
                        result = await _loopringValidator.CreateLoopringTransactionAsync(toAddress, amount, currency);
                        break;
                    case "dydx":
                        result = await _dyDxValidator.CreateDyDxTransactionAsync(toAddress, amount, currency);
                        break;
                    case "polygonhermez":
                    case "hermez":
                        result = await _polygonHermezValidator.CreatePolygonHermezTransactionAsync(toAddress, amount, currency);
                        break;
                    case "aztec":
                        result = await _aztecValidator.CreateAztecTransactionAsync(toAddress, amount, currency);
                        break;
                    case "fuel":
                        result = await _fuelValidator.CreateFuelTransactionAsync(toAddress, amount, currency);
                        break;
                    case "cartesi":
                    case "ctsi":
                        result = await _cartesiValidator.CreateCartesiTransactionAsync(toAddress, amount, currency);
                        break;
                    case "skale":
                    case "skl":
                        result = await _skaleValidator.CreateSkaleTransactionAsync(toAddress, amount, currency);
                        break;
                    case "maticplasma":
                    case "plasma":
                        result = await _maticPlasmaValidator.CreateMaticPlasmaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "omgnetwork":
                    case "omg":
                        result = await _omgNetworkValidator.CreateOmgNetworkTransactionAsync(toAddress, amount, currency);
                        break;
                    case "arbitrumone":
                    case "arbone":
                        result = await _arbitrumOneValidator.CreateArbitrumOneTransactionAsync(toAddress, amount, currency);
                        break;
                    case "optimismmainnet":
                    case "opmainnet":
                        result = await _optimismMainnetValidator.CreateOptimismMainnetTransactionAsync(toAddress, amount, currency);
                        break;
                    case "polygonpos":
                    case "maticpos":
                        result = await _polygonPosValidator.CreatePolygonPosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "xdai":
                        result = await _xDaiValidator.CreateXDaiTransactionAsync(toAddress, amount, currency);
                        break;
                    case "ronin":
                    case "ron":
                        result = await _roninValidator.CreateRoninTransactionAsync(toAddress, amount, currency);
                        break;
                    case "internetcomputer":
                    case "icp":
                        result = await _internetComputerValidator.CreateInternetComputerTransactionAsync(toAddress, amount, currency);
                        break;
                    case "theta":
                        result = await _thetaValidator.CreateThetaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "vechain":
                    case "vet":
                        result = await _veChainValidator.CreateVeChainTransactionAsync(toAddress, amount, currency);
                        break;
                    case "iota":
                    case "miota":
                        result = await _iotaValidator.CreateIotaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "ontology":
                    case "ont":
                        result = await _ontologyValidator.CreateOntologyTransactionAsync(toAddress, amount, currency);
                        break;
                    case "icon":
                    case "icx":
                        result = await _iconValidator.CreateIconTransactionAsync(toAddress, amount, currency);
                        break;
                    case "qtum":
                        result = await _qtumValidator.CreateQtumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "stratis":
                    case "strax":
                        result = await _stratisValidator.CreateStratisTransactionAsync(toAddress, amount, currency);
                        break;
                    case "liskl2":
                    case "lskl2":
                        result = await _liskL2Validator.CreateLiskL2TransactionAsync(toAddress, amount, currency);
                        break;
                    case "ark":
                        result = await _arkValidator.CreateArkTransactionAsync(toAddress, amount, currency);
                        break;
                    case "nano":
                        result = await _nanoValidator.CreateNanoTransactionAsync(toAddress, amount, currency);
                        break;
                    case "mina":
                        result = await _minaValidator.CreateMinaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "kadena":
                    case "kda":
                        result = await _kadenaValidator.CreateKadenaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "secret":
                    case "scrt":
                        result = await _secretValidator.CreateSecretTransactionAsync(toAddress, amount, currency);
                        break;
                    case "injective":
                    case "inj":
                        result = await _injectiveValidator.CreateInjectiveTransactionAsync(toAddress, amount, currency);
                        break;
                    case "osmosis":
                    case "osmo":
                        result = await _osmosisValidator.CreateOsmosisTransactionAsync(toAddress, amount, currency);
                        break;
                    case "thorchain":
                    case "rune":
                        result = await _thorchainValidator.CreateThorchainTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bitcoincore":
                        result = await _bitcoinCoreValidator.CreateBitcoinCoreTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinsv":
                    case "bsv":
                        result = await _bitcoinSVValidator.CreateBitcoinSVTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoingold":
                    case "btg":
                        result = await _bitcoinGoldValidator.CreateBitcoinGoldTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoindiamond":
                    case "bcd":
                        result = await _bitcoinDiamondValidator.CreateBitcoinDiamondTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinprivate":
                    case "btcp":
                        result = await _bitcoinPrivateValidator.CreateBitcoinPrivateTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinz":
                    case "btcz":
                        result = await _bitcoinZValidator.CreateBitcoinZTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinatom":
                    case "bca":
                        result = await _bitcoinAtomValidator.CreateBitcoinAtomTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinrhodium":
                    case "xrc":
                        result = await _bitcoinRhodiumValidator.CreateBitcoinRhodiumTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoininterest":
                    case "bci":
                        result = await _bitcoinInterestValidator.CreateBitcoinInterestTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinhd":
                    case "bhd":
                        result = await _bitcoinHDValidator.CreateBitcoinHDTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinx":
                    case "bcx":
                        result = await _bitcoinXValidator.CreateBitcoinXTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinplus":
                    case "xbc":
                        result = await _bitcoinPlusValidator.CreateBitcoinPlusTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoindark":
                    case "btcd":
                        result = await _bitcoinDarkValidator.CreateBitcoinDarkTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinfast":
                    case "bcf":
                        result = await _bitcoinFastValidator.CreateBitcoinFastTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoingreen":
                    case "bitg":
                        result = await _bitcoinGreenValidator.CreateBitcoinGreenTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinred":
                    case "btcred":
                        result = await _bitcoinRedValidator.CreateBitcoinRedTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinwhite":
                    case "btw":
                        result = await _bitcoinWhiteValidator.CreateBitcoinWhiteTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinblue":
                    case "blue":
                        result = await _bitcoinBlueValidator.CreateBitcoinBlueTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinlightning":
                    case "btcln":
                        result = await _bitcoinLightningValidator.CreateBitcoinLightningTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoinsegwit":
                    case "btcsegwit":
                        result = await _bitcoinSegwitValidator.CreateBitcoinSegwitTransactionAsync(toAddress, amount);
                        break;
                    default:
                        await _auditTrail.LogAsync("ValidatorCoordinatorUnsupportedNetwork", new { network, toAddress, amount, currency });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult
                        {
                            Success = false,
                            Error = $"Unsupported blockchain: {network}",
                            TransactionHash = string.Empty
                        };
                }

                return result ?? new KoreChain.Validators.Types.ValidatorTransactionResult
                {
                    Success = false,
                    Error = "Transaction creation failed",
                    TransactionHash = string.Empty
                };
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> CreateTransactionAsync(string blockchain, string toAddress, double amount)
        {
            var result = await CreateTransactionAsync(blockchain, toAddress, amount, blockchain.ToUpper());
            return new KoreChain.Validators.Types.ValidatorTransactionResult
            {
                Success = result.Success,
                TransactionHash = result.TransactionHash,
                Error = result.Error
            };
        }

        public async Task<KoreChain.Validators.Types.ValidatorTransactionResult> ValidateTransactionAsync(string blockchain, string txHash)
        {
            try
            {
                switch (blockchain.ToLower())
                {
                    case "ethereum":
                    case "eth":
                        return await _ethereumValidator.ValidateTransactionAsync(txHash);
                    case "tron":
                    case "trx":
                        return await _tronValidator.ValidateTransactionAsync(txHash);
                    case "bitcoin":
                    case "btc":
                        return await _bitcoinValidator.ValidateTransactionAsync(txHash);
                    case "polygon":
                    case "matic":
                        return await _polygonValidator.ValidateTransactionAsync(txHash);
                    case "bsc":
                    case "bnb":
                        return await _bscValidator.ValidateTransactionAsync(txHash);
                    case "avalanche":
                    case "avax":
                        return await _avalancheValidator.ValidateTransactionAsync(txHash);
                    case "arbitrum":
                    case "arb":
                        return await _arbitrumValidator.ValidateTransactionAsync(txHash);
                    case "fantom":
                    case "ftm":
                        return await _fantomValidator.ValidateTransactionAsync(txHash);
                    case "cronos":
                    case "cro":
                        return await _cronosValidator.ValidateTransactionAsync(txHash);
                    case "moonbeam":
                    case "glmr":
                        return await _moonbeamValidator.ValidateTransactionAsync(txHash);
                    case "optimism":
                    case "op":
                        return await _optimismValidator.ValidateTransactionAsync(txHash);
                    case "moonriver":
                    case "movr":
                        return await _moonriverValidator.ValidateTransactionAsync(txHash);
                    case "harmony":
                    case "one":
                        return await _harmonyValidator.ValidateTransactionAsync(txHash);
                    case "celo":
                        return await _celoValidator.ValidateTransactionAsync(txHash);
                    case "aurora":
                        return await _auroraValidator.ValidateTransactionAsync(txHash);
                    case "evmos":
                        return await _evmosValidator.ValidateTransactionAsync(txHash);
                    case "kava":
                        return await _kavaValidator.ValidateTransactionAsync(txHash);
                    case "metis":
                        return await _metisValidator.ValidateTransactionAsync(txHash);
                    case "boba":
                        return await _bobaValidator.ValidateTransactionAsync(txHash);
                    case "base":
                        return await _baseValidator.ValidateTransactionAsync(txHash);
                    case "linea":
                        return await _lineaValidator.ValidateTransactionAsync(txHash);
                    case "scroll":
                        return await _scrollValidator.ValidateTransactionAsync(txHash);
                    case "zksyncera":
                    case "zksync":
                        return await _zkSyncEraValidator.ValidateTransactionAsync(txHash);
                    case "polygonzkevm":
                    case "polygonzk":
                        return await _polygonZkEvmValidator.ValidateTransactionAsync(txHash);
                    case "arbitrumnova":
                    case "arbnova":
                        return await _arbitrumNovaValidator.ValidateTransactionAsync(txHash);
                    case "mantle":
                    case "mnt":
                        return await _mantleValidator.ValidateTransactionAsync(txHash);
                    case "blast":
                        return await _blastValidator.ValidateTransactionAsync(txHash);
                    case "mode":
                        return await _modeValidator.ValidateTransactionAsync(txHash);
                    case "frax":
                        return await _fraxValidator.ValidateTransactionAsync(txHash);
                    case "lisk":
                    case "lsk":
                        return await _liskValidator.ValidateTransactionAsync(txHash);
                    case "taiko":
                        return await _taikoValidator.ValidateTransactionAsync(txHash);
                    case "immutablex":
                    case "imx":
                        return await _immutableXValidator.ValidateTransactionAsync(txHash);
                    case "gnosis":
                    case "gno":
                        return await _gnosisValidator.ValidateTransactionAsync(txHash);
                    case "klaytn":
                    case "klay":
                        return await _klaytnValidator.ValidateTransactionAsync(txHash);
                    case "oasis":
                    case "rose":
                        return await _oasisValidator.ValidateTransactionAsync(txHash);
                    case "fuse":
                        return await _fuseValidator.ValidateTransactionAsync(txHash);
                    case "solana":
                    case "sol":
                        return await _solanaValidator.ValidateTransactionAsync(txHash);
                    case "cardano":
                    case "ada":
                        return await _cardanoValidator.ValidateTransactionAsync(txHash);
                    case "polkadot":
                    case "dot":
                        return await _polkadotValidator.ValidateTransactionAsync(txHash);
                    case "cosmos":
                    case "atom":
                        return await _cosmosValidator.ValidateTransactionAsync(txHash);
                    case "near":
                        return await _nearValidator.ValidateTransactionAsync(txHash);
                    case "aptos":
                    case "apt":
                        return await _aptosValidator.ValidateTransactionAsync(txHash);
                    case "terra":
                    case "luna":
                        return await _terraValidator.ValidateTransactionAsync(txHash);
                    case "algorand":
                    case "algo":
                        return await _algorandValidator.ValidateTransactionAsync(txHash);
                    case "sui":
                        return await _suiValidator.ValidateTransactionAsync(txHash);
                    case "hedera":
                    case "hbar":
                        return await _hederaValidator.ValidateTransactionAsync(txHash);
                    case "stellar":
                    case "xlm":
                        return await _stellarValidator.ValidateTransactionAsync(txHash);
                    case "ripple":
                    case "xrp":
                        return await _rippleValidator.ValidateTransactionAsync(txHash);
                    case "litecoin":
                    case "ltc":
                        return await _litecoinValidator.ValidateTransactionAsync(txHash);
                    case "bitcoincash":
                    case "bch":
                        return await _bitcoinCashValidator.ValidateTransactionAsync(txHash);
                    case "dogecoin":
                    case "doge":
                        return await _dogecoinValidator.ValidateTransactionAsync(txHash);
                    case "zcash":
                    case "zec":
                        return await _zcashValidator.ValidateTransactionAsync(txHash);
                    case "monero":
                    case "xmr":
                        return await _moneroValidator.ValidateTransactionAsync(txHash);
                    case "dash":
                        return await _dashValidator.ValidateTransactionAsync(txHash);
                    case "filecoin":
                    case "fil":
                        return await _filecoinValidator.ValidateTransactionAsync(txHash);
                    case "kusama":
                    case "ksm":
                        return await _kusamaValidator.ValidateTransactionAsync(txHash);
                    case "tezos":
                    case "xtz":
                        return await _tezosValidator.ValidateTransactionAsync(txHash);
                    case "flow":
                        return await _flowValidator.ValidateTransactionAsync(txHash);
                    case "elrond":
                    case "egld":
                        return await _elrondValidator.ValidateTransactionAsync(txHash);
                    case "zilliqa":
                    case "zil":
                        return await _zilliqaValidator.ValidateTransactionAsync(txHash);
                    case "waves":
                        return await _wavesValidator.ValidateTransactionAsync(txHash);
                    case "neo":
                        return await _neoValidator.ValidateTransactionAsync(txHash);
                    case "starknet":
                    case "strk":
                        return await _starknetValidator.ValidateTransactionAsync(txHash);
                    case "loopring":
                    case "lrc":
                        return await _loopringValidator.ValidateTransactionAsync(txHash);
                    case "dydx":
                        return await _dyDxValidator.ValidateTransactionAsync(txHash);
                    case "polygonhermez":
                    case "hermez":
                        return await _polygonHermezValidator.ValidateTransactionAsync(txHash);
                    case "aztec":
                        return await _aztecValidator.ValidateTransactionAsync(txHash);
                    case "fuel":
                        return await _fuelValidator.ValidateTransactionAsync(txHash);
                    case "cartesi":
                    case "ctsi":
                        return await _cartesiValidator.ValidateTransactionAsync(txHash);
                    case "skale":
                    case "skl":
                        return await _skaleValidator.ValidateTransactionAsync(txHash);
                    case "maticplasma":
                    case "plasma":
                        return await _maticPlasmaValidator.ValidateTransactionAsync(txHash);
                    case "omgnetwork":
                    case "omg":
                        return await _omgNetworkValidator.ValidateTransactionAsync(txHash);
                    case "arbitrumone":
                    case "arbone":
                        return await _arbitrumOneValidator.ValidateTransactionAsync(txHash);
                    case "optimismmainnet":
                    case "opmainnet":
                        return await _optimismMainnetValidator.ValidateTransactionAsync(txHash);
                    case "polygonpos":
                    case "maticpos":
                        return await _polygonPosValidator.ValidateTransactionAsync(txHash);
                    case "xdai":
                        return await _xDaiValidator.ValidateTransactionAsync(txHash);
                    case "ronin":
                    case "ron":
                        return await _roninValidator.ValidateTransactionAsync(txHash);
                    case "internetcomputer":
                    case "icp":
                        return await _internetComputerValidator.ValidateTransactionAsync(txHash);
                    case "theta":
                        return await _thetaValidator.ValidateTransactionAsync(txHash);
                    case "vechain":
                    case "vet":
                        return await _veChainValidator.ValidateTransactionAsync(txHash);
                    case "iota":
                    case "miota":
                        return await _iotaValidator.ValidateTransactionAsync(txHash);
                    case "ontology":
                    case "ont":
                        return await _ontologyValidator.ValidateTransactionAsync(txHash);
                    case "icon":
                    case "icx":
                        return await _iconValidator.ValidateTransactionAsync(txHash);
                    case "qtum":
                        return await _qtumValidator.ValidateTransactionAsync(txHash);
                    case "stratis":
                    case "strax":
                        return await _stratisValidator.ValidateTransactionAsync(txHash);
                    case "liskl2":
                    case "lskl2":
                        return await _liskL2Validator.ValidateTransactionAsync(txHash);
                    case "ark":
                        return await _arkValidator.ValidateTransactionAsync(txHash);
                    case "nano":
                        return await _nanoValidator.ValidateTransactionAsync(txHash);
                    case "mina":
                        return await _minaValidator.ValidateTransactionAsync(txHash);
                    case "kadena":
                    case "kda":
                        return await _kadenaValidator.ValidateTransactionAsync(txHash);
                    case "secret":
                    case "scrt":
                        return await _secretValidator.ValidateTransactionAsync(txHash);
                    case "injective":
                    case "inj":
                        return await _injectiveValidator.ValidateTransactionAsync(txHash);
                    case "osmosis":
                    case "osmo":
                        return await _osmosisValidator.ValidateTransactionAsync(txHash);
                    case "thorchain":
                    case "rune":
                        return await _thorchainValidator.ValidateTransactionAsync(txHash);
                    case "bitcoincore":
                        return await _bitcoinCoreValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinsv":
                    case "bsv":
                        return await _bitcoinSVValidator.ValidateTransactionAsync(txHash);
                    case "bitcoingold":
                    case "btg":
                        return await _bitcoinGoldValidator.ValidateTransactionAsync(txHash);
                    case "bitcoindiamond":
                    case "bcd":
                        return await _bitcoinDiamondValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinprivate":
                    case "btcp":
                        return await _bitcoinPrivateValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinz":
                    case "btcz":
                        return await _bitcoinZValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinatom":
                    case "bca":
                        return await _bitcoinAtomValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinrhodium":
                    case "xrc":
                        return await _bitcoinRhodiumValidator.ValidateTransactionAsync(txHash);
                    case "bitcoininterest":
                    case "bci":
                        return await _bitcoinInterestValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinhd":
                    case "bhd":
                        return await _bitcoinHDValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinx":
                    case "bcx":
                        return await _bitcoinXValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinplus":
                    case "xbc":
                        return await _bitcoinPlusValidator.ValidateTransactionAsync(txHash);
                    case "bitcoindark":
                    case "btcd":
                        return await _bitcoinDarkValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinfast":
                    case "bcf":
                        return await _bitcoinFastValidator.ValidateTransactionAsync(txHash);
                    case "bitcoingreen":
                    case "bitg":
                        return await _bitcoinGreenValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinred":
                    case "btcred":
                        return await _bitcoinRedValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinwhite":
                    case "btw":
                        return await _bitcoinWhiteValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinblue":
                    case "blue":
                        return await _bitcoinBlueValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinlightning":
                    case "btcln":
                        return await _bitcoinLightningValidator.ValidateTransactionAsync(txHash);
                    case "bitcoinsegwit":
                    case "btcsegwit":
                        return await _bitcoinSegwitValidator.ValidateTransactionAsync(txHash);
                    default:
                        await _auditTrail.LogAsync("ValidatorCoordinatorUnsupportedNetwork", new { blockchain, txHash });
                        return new KoreChain.Validators.Types.ValidatorTransactionResult
                        {
                            Success = false,
                            Error = $"Unsupported blockchain: {blockchain}",
                            TransactionHash = txHash
                        };
                }
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        public async Task<ValidatorHealthStatus> GetValidatorHealthAsync()
        {
            try
            {
                var healthTasks = new Dictionary<string, Task<bool>>
                {
                    ["ethereum"] = _ethereumValidator.IsValidatorRunningAsync(),
                    ["tron"] = _tronValidator.IsValidatorRunningAsync(),
                    ["bitcoin"] = _bitcoinValidator.IsValidatorRunningAsync(),
                    ["polygon"] = _polygonValidator.IsValidatorRunningAsync(),
                    ["bsc"] = _bscValidator.IsValidatorRunningAsync(),
                    ["avalanche"] = _avalancheValidator.IsValidatorRunningAsync(),
                    ["arbitrum"] = _arbitrumValidator.IsValidatorRunningAsync(),
                    ["fantom"] = _fantomValidator.IsValidatorRunningAsync(),
                    ["cronos"] = _cronosValidator.IsValidatorRunningAsync(),
                    ["moonbeam"] = _moonbeamValidator.IsValidatorRunningAsync(),
                    ["optimism"] = _optimismValidator.IsValidatorRunningAsync(),
                    ["moonriver"] = _moonriverValidator.IsValidatorRunningAsync(),
                    ["harmony"] = _harmonyValidator.IsValidatorRunningAsync(),
                    ["celo"] = _celoValidator.IsValidatorRunningAsync(),
                    ["aurora"] = _auroraValidator.IsValidatorRunningAsync(),
                    ["evmos"] = _evmosValidator.IsValidatorRunningAsync(),
                    ["kava"] = _kavaValidator.IsValidatorRunningAsync(),
                    ["metis"] = _metisValidator.IsValidatorRunningAsync(),
                    ["boba"] = _bobaValidator.IsValidatorRunningAsync(),
                    ["base"] = _baseValidator.IsValidatorRunningAsync(),
                    ["linea"] = _lineaValidator.IsValidatorRunningAsync(),
                    ["scroll"] = _scrollValidator.IsValidatorRunningAsync(),
                    ["zksyncera"] = _zkSyncEraValidator.IsValidatorRunningAsync(),
                    ["polygonzkevm"] = _polygonZkEvmValidator.IsValidatorRunningAsync(),
                    ["arbitrumnova"] = _arbitrumNovaValidator.IsValidatorRunningAsync(),
                    ["mantle"] = _mantleValidator.IsValidatorRunningAsync(),
                    ["blast"] = _blastValidator.IsValidatorRunningAsync(),
                    ["mode"] = _modeValidator.IsValidatorRunningAsync(),
                    ["frax"] = _fraxValidator.IsValidatorRunningAsync(),
                    ["lisk"] = _liskValidator.IsValidatorRunningAsync(),
                    ["taiko"] = _taikoValidator.IsValidatorRunningAsync(),
                    ["immutablex"] = _immutableXValidator.IsValidatorRunningAsync(),
                    ["gnosis"] = _gnosisValidator.IsValidatorRunningAsync(),
                    ["klaytn"] = _klaytnValidator.IsValidatorRunningAsync(),
                    ["oasis"] = _oasisValidator.IsValidatorRunningAsync(),
                    ["fuse"] = _fuseValidator.IsValidatorRunningAsync(),
                    ["solana"] = _solanaValidator.IsValidatorRunningAsync(),
                    ["cardano"] = _cardanoValidator.IsValidatorRunningAsync(),
                    ["polkadot"] = _polkadotValidator.IsValidatorRunningAsync(),
                    ["cosmos"] = _cosmosValidator.IsValidatorRunningAsync(),
                    ["near"] = _nearValidator.IsValidatorRunningAsync(),
                    ["aptos"] = _aptosValidator.IsValidatorRunningAsync(),
                    ["terra"] = _terraValidator.IsValidatorRunningAsync(),
                    ["algorand"] = _algorandValidator.IsValidatorRunningAsync(),
                    ["sui"] = _suiValidator.IsValidatorRunningAsync(),
                    ["hedera"] = _hederaValidator.IsValidatorRunningAsync(),
                    ["stellar"] = _stellarValidator.IsValidatorRunningAsync(),
                    ["ripple"] = _rippleValidator.IsValidatorRunningAsync(),
                    ["litecoin"] = _litecoinValidator.IsValidatorRunningAsync(),
                    ["bitcoincash"] = _bitcoinCashValidator.IsValidatorRunningAsync(),
                    ["dogecoin"] = _dogecoinValidator.IsValidatorRunningAsync(),
                    ["zcash"] = _zcashValidator.IsValidatorRunningAsync(),
                    ["monero"] = _moneroValidator.IsValidatorRunningAsync(),
                    ["dash"] = _dashValidator.IsValidatorRunningAsync(),
                    ["filecoin"] = _filecoinValidator.IsValidatorRunningAsync(),
                    ["kusama"] = _kusamaValidator.IsValidatorRunningAsync(),
                    ["tezos"] = _tezosValidator.IsValidatorRunningAsync(),
                    ["flow"] = _flowValidator.IsValidatorRunningAsync(),
                    ["elrond"] = _elrondValidator.IsValidatorRunningAsync(),
                    ["zilliqa"] = _zilliqaValidator.IsValidatorRunningAsync(),
                    ["waves"] = _wavesValidator.IsValidatorRunningAsync(),
                    ["neo"] = _neoValidator.IsValidatorRunningAsync(),
                    ["starknet"] = _starknetValidator.IsValidatorRunningAsync(),
                    ["loopring"] = _loopringValidator.IsValidatorRunningAsync(),
                    ["dydx"] = _dyDxValidator.IsValidatorRunningAsync(),
                    ["polygonhermez"] = _polygonHermezValidator.IsValidatorRunningAsync(),
                    ["aztec"] = _aztecValidator.IsValidatorRunningAsync(),
                    ["fuel"] = _fuelValidator.IsValidatorRunningAsync(),
                    ["cartesi"] = _cartesiValidator.IsValidatorRunningAsync(),
                    ["skale"] = _skaleValidator.IsValidatorRunningAsync(),
                    ["maticplasma"] = _maticPlasmaValidator.IsValidatorRunningAsync(),
                    ["omgnetwork"] = _omgNetworkValidator.IsValidatorRunningAsync(),
                    ["arbitrumone"] = _arbitrumOneValidator.IsValidatorRunningAsync(),
                    ["optimismmainnet"] = _optimismMainnetValidator.IsValidatorRunningAsync(),
                    ["polygonpos"] = _polygonPosValidator.IsValidatorRunningAsync(),
                    ["xdai"] = _xDaiValidator.IsValidatorRunningAsync(),
                    ["ronin"] = _roninValidator.IsValidatorRunningAsync(),
                    ["internetcomputer"] = _internetComputerValidator.IsValidatorRunningAsync(),
                    ["theta"] = _thetaValidator.IsValidatorRunningAsync(),
                    ["vechain"] = _veChainValidator.IsValidatorRunningAsync(),
                    ["iota"] = _iotaValidator.IsValidatorRunningAsync(),
                    ["ontology"] = _ontologyValidator.IsValidatorRunningAsync(),
                    ["icon"] = _iconValidator.IsValidatorRunningAsync(),
                    ["qtum"] = _qtumValidator.IsValidatorRunningAsync(),
                    ["stratis"] = _stratisValidator.IsValidatorRunningAsync(),
                    ["liskl2"] = _liskL2Validator.IsValidatorRunningAsync(),
                    ["ark"] = _arkValidator.IsValidatorRunningAsync(),
                    ["nano"] = _nanoValidator.IsValidatorRunningAsync(),
                    ["mina"] = _minaValidator.IsValidatorRunningAsync(),
                    ["kadena"] = _kadenaValidator.IsValidatorRunningAsync(),
                    ["secret"] = _secretValidator.IsValidatorRunningAsync(),
                    ["injective"] = _injectiveValidator.IsValidatorRunningAsync(),
                    ["osmosis"] = _osmosisValidator.IsValidatorRunningAsync(),
                    ["thorchain"] = _thorchainValidator.IsValidatorRunningAsync(),
                    ["bitcoincore"] = _bitcoinCoreValidator.IsValidatorRunningAsync(),
                    ["bitcoinsv"] = _bitcoinSVValidator.IsValidatorRunningAsync(),
                    ["bitcoingold"] = _bitcoinGoldValidator.IsValidatorRunningAsync(),
                    ["bitcoindiamond"] = _bitcoinDiamondValidator.IsValidatorRunningAsync(),
                    ["bitcoinprivate"] = _bitcoinPrivateValidator.IsValidatorRunningAsync(),
                    ["bitcoinz"] = _bitcoinZValidator.IsValidatorRunningAsync(),
                    ["bitcoinatom"] = _bitcoinAtomValidator.IsValidatorRunningAsync(),
                    ["bitcoinrhodium"] = _bitcoinRhodiumValidator.IsValidatorRunningAsync(),
                    ["bitcoininterest"] = _bitcoinInterestValidator.IsValidatorRunningAsync(),
                    ["bitcoinhd"] = _bitcoinHDValidator.IsValidatorRunningAsync(),
                    ["bitcoinx"] = _bitcoinXValidator.IsValidatorRunningAsync(),
                    ["bitcoinplus"] = _bitcoinPlusValidator.IsValidatorRunningAsync(),
                    ["bitcoindark"] = _bitcoinDarkValidator.IsValidatorRunningAsync(),
                    ["bitcoinfast"] = _bitcoinFastValidator.IsValidatorRunningAsync(),
                    ["bitcoingreen"] = _bitcoinGreenValidator.IsValidatorRunningAsync(),
                    ["bitcoinred"] = _bitcoinRedValidator.IsValidatorRunningAsync(),
                    ["bitcoinwhite"] = _bitcoinWhiteValidator.IsValidatorRunningAsync(),
                    ["bitcoinblue"] = _bitcoinBlueValidator.IsValidatorRunningAsync(),
                    ["bitcoinlightning"] = _bitcoinLightningValidator.IsValidatorRunningAsync(),
                    ["bitcoinsegwit"] = _bitcoinSegwitValidator.IsValidatorRunningAsync(),
                };

                await Task.WhenAll(healthTasks.Values);

                var statuses = healthTasks.ToDictionary(kv => kv.Key, kv => kv.Value.Result);
                var healthyCount = statuses.Count(kv => kv.Value);

                return new ValidatorHealthStatus
                {
                    IsHealthy = statuses["ethereum"] && statuses["tron"] && statuses["bitcoin"],
                    EthereumValidator = statuses["ethereum"],
                    TronValidator = statuses["tron"],
                    BitcoinValidator = statuses["bitcoin"],
                    TotalValidators = statuses.Count,
                    HealthyValidators = healthyCount,
                    UnhealthyValidators = statuses.Count - healthyCount,
                    ValidatorStatuses = statuses,
                    LastChecked = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                return new ValidatorHealthStatus
                {
                    IsHealthy = false,
                    EthereumValidator = false,
                    TronValidator = false,
                    BitcoinValidator = false,
                    TotalValidators = 0,
                    HealthyValidators = 0,
                    UnhealthyValidators = 0,
                    ValidatorStatuses = new Dictionary<string, bool>(),
                    LastChecked = DateTime.UtcNow,
                    Error = ex.Message
                };
            }
        }

        public async Task<bool> AreValidatorsHealthyAsync()
        {
            var health = await GetValidatorHealthAsync();
            return health.IsHealthy;
        }
    }

    public class ValidatorHealthStatus
    {
        public bool IsHealthy { get; set; }
        public bool EthereumValidator { get; set; }
        public bool TronValidator { get; set; }
        public bool BitcoinValidator { get; set; }
        public int TotalValidators { get; set; }
        public int HealthyValidators { get; set; }
        public int UnhealthyValidators { get; set; }
        public Dictionary<string, bool> ValidatorStatuses { get; set; } = new Dictionary<string, bool>();
        public DateTime LastChecked { get; set; }
        public string Error { get; set; } = string.Empty;
    }
}
