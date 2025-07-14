using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{
    public interface IValidatorCoordinatorService
    {
        Task<ValidatorTransactionResult> ExecuteBlockchainTransactionAsync(string network, string toAddress, double amount, string currency);
        Task<bool> AreValidatorsHealthyAsync();
        Task<ValidatorHealthStatus> GetValidatorHealthStatusAsync();
    }

    public class ValidatorCoordinatorService : IValidatorCoordinatorService
    {
        private readonly IEthereumValidatorService _ethereumValidator;
        private readonly ITronValidatorService _tronValidator;
        private readonly IPolygonValidatorService _polygonValidator;
        private readonly IBscValidatorService _bscValidator;
        private readonly IAvalancheValidatorService _avalancheValidator;
        private readonly IArbitrumValidatorService _arbitrumValidator;
        private readonly IBitcoinValidatorService _bitcoinValidator;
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
        private readonly IBitcoinCashValidatorService _bitcoinCashValidator;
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
            IPolygonValidatorService polygonValidator,
            IBscValidatorService bscValidator,
            IAvalancheValidatorService avalancheValidator,
            IArbitrumValidatorService arbitrumValidator,
<<<<<<< HEAD
            IBitcoinValidatorService bitcoinValidator,
||||||| 5df19c0b
=======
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
            IBitcoinCashValidatorService bitcoinCashValidator,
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
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _ethereumValidator = ethereumValidator;
            _tronValidator = tronValidator;
            _polygonValidator = polygonValidator;
            _bscValidator = bscValidator;
            _avalancheValidator = avalancheValidator;
            _arbitrumValidator = arbitrumValidator;
<<<<<<< HEAD
            _bitcoinValidator = bitcoinValidator;
||||||| 5df19c0b
=======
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
            _bitcoinCashValidator = bitcoinCashValidator;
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
            _bitcoinBlueValidator = bitcoinBlueValidator;
            _bitcoinLightningValidator = bitcoinLightningValidator;
            _bitcoinSegwitValidator = bitcoinSegwitValidator;
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
            _auditTrail = auditTrail;
            _configuration = configuration;
        }

        public async Task<ValidatorTransactionResult> ExecuteBlockchainTransactionAsync(string network, string toAddress, double amount, string currency)
        {
            try
            {
                ValidatorTransactionResult result;

                switch (network.ToLower())
                {
                    case "ethereum":
                    case "erc20":
                        result = await _ethereumValidator.CreateEthereumTransactionAsync(toAddress, amount, currency);
                        break;
                    case "tron":
                    case "trc20":
                        result = await _tronValidator.CreateTronTransactionAsync(toAddress, amount, currency);
                        break;
                    case "polygon":
                    case "matic":
                        result = await _polygonValidator.CreatePolygonTransactionAsync(toAddress, amount, currency);
                        break;
                    case "bsc":
                    case "binance":
                        result = await _bscValidator.CreateBscTransactionAsync(toAddress, amount, currency);
                        break;
                    case "avalanche":
                    case "avax":
                        result = await _avalancheValidator.CreateAvalancheTransactionAsync(toAddress, amount, currency);
                        break;
                    case "arbitrum":
                    case "arb":
                        result = await _arbitrumValidator.CreateArbitrumTransactionAsync(toAddress, amount, currency);
                        break;
<<<<<<< HEAD
                    case "bitcoin":
                    case "btc":
                        result = await _bitcoinValidator.CreateBitcoinTransactionAsync(toAddress, amount, currency);
                        break;
||||||| 5df19c0b
=======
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
                    case "celo":
                        result = await _celoValidator.CreateCeloTransactionAsync(toAddress, amount, currency);
                        break;
                    case "aurora":
                    case "aurora":
                        result = await _auroraValidator.CreateAuroraTransactionAsync(toAddress, amount, currency);
                        break;
                    case "evmos":
                    case "evmos":
                        result = await _evmosValidator.CreateEvmosTransactionAsync(toAddress, amount, currency);
                        break;
                    case "kava":
                    case "kava":
                        result = await _kavaValidator.CreateKavaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "metis":
                    case "metis":
                        result = await _metisValidator.CreateMetisTransactionAsync(toAddress, amount, currency);
                        break;
                    case "boba":
                    case "boba":
                        result = await _bobaValidator.CreateBobaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "base":
                    case "base":
                        result = await _baseValidator.CreateBaseTransactionAsync(toAddress, amount, currency);
                        break;
                    case "linea":
                    case "linea":
                        result = await _lineaValidator.CreateLineaTransactionAsync(toAddress, amount, currency);
                        break;
                    case "scroll":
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
                    case "blast":
                        result = await _blastValidator.CreateBlastTransactionAsync(toAddress, amount, currency);
                        break;
                    case "mode":
                    case "mode":
                        result = await _modeValidator.CreateModeTransactionAsync(toAddress, amount, currency);
                        break;
                    case "frax":
                    case "frax":
                        result = await _fraxValidator.CreateFraxTransactionAsync(toAddress, amount, currency);
                        break;
                    case "lisk":
                    case "lsk":
                        result = await _liskValidator.CreateLiskTransactionAsync(toAddress, amount, currency);
                        break;
                    case "taiko":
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
                        result = await _bitcoinCashValidator.CreateBitcoinCashTransactionAsync(toAddress, amount, currency);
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
                    case "waves":
                        result = await _wavesValidator.CreateWavesTransactionAsync(toAddress, amount, currency);
                        break;
                    case "neo":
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
                    case "dydx":
                        result = await _dyDxValidator.CreateDyDxTransactionAsync(toAddress, amount, currency);
                        break;
                    case "polygonhermez":
                    case "hermez":
                        result = await _polygonHermezValidator.CreatePolygonHermezTransactionAsync(toAddress, amount, currency);
                        break;
                    case "aztec":
                    case "aztec":
                        result = await _aztecValidator.CreateAztecTransactionAsync(toAddress, amount, currency);
                        break;
                    case "fuel":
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
                    case "ark":
                        result = await _arkValidator.CreateArkTransactionAsync(toAddress, amount, currency);
                        break;
                    case "nano":
                    case "nano":
                        result = await _nanoValidator.CreateNanoTransactionAsync(toAddress, amount, currency);
                        break;
                    case "mina":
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
                    case "btc":
                        result = await _bitcoinCoreValidator.CreateBitcoinCoreTransactionAsync(toAddress, amount);
                        break;
                    case "bitcoincash":
                    case "bch":
                        result = await _bitcoinCashValidator.CreateBitcoinCashTransactionAsync(toAddress, amount);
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
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
                    default:
                        await _auditTrail.LogAsync("ValidatorCoordinatorUnsupportedNetwork", new { network, toAddress, amount, currency });
                        return new ValidatorTransactionResult 
                        { 
                            Success = false, 
                            Error = $"Unsupported network: {network}",
                            TransactionHash = string.Empty
                        };
                }

                await _auditTrail.LogAsync("ValidatorCoordinatorTransaction", new 
                { 
                    network, 
                    toAddress, 
                    amount, 
                    currency,
                    success = result.Success,
                    txHash = result.TransactionHash,
                    error = result.Error,
                    timestamp = DateTime.UtcNow
                });

                return result;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ValidatorCoordinatorError", new { error = ex.Message, network, toAddress, amount, currency });
                return new ValidatorTransactionResult 
                { 
                    Success = false, 
                    Error = ex.Message,
                    TransactionHash = string.Empty
                };
            }
        }

        public async Task<bool> AreValidatorsHealthyAsync()
        {
            var ethereumHealthy = await _ethereumValidator.IsValidatorRunningAsync();
            var tronHealthy = await _tronValidator.IsValidatorRunningAsync();
            var polygonHealthy = await _polygonValidator.IsValidatorRunningAsync();
            var bscHealthy = await _bscValidator.IsValidatorRunningAsync();
            var avalancheHealthy = await _avalancheValidator.IsValidatorRunningAsync();
            var arbitrumHealthy = await _arbitrumValidator.IsValidatorRunningAsync();
<<<<<<< HEAD
            var bitcoinHealthy = await _bitcoinValidator.IsValidatorRunningAsync();
||||||| 5df19c0b
=======
            var fantomHealthy = await _fantomValidator.IsValidatorRunningAsync();
            var cronosHealthy = await _cronosValidator.IsValidatorRunningAsync();
            var moonbeamHealthy = await _moonbeamValidator.IsValidatorRunningAsync();
            var optimismHealthy = await _optimismValidator.IsValidatorRunningAsync();
            var moonriverHealthy = await _moonriverValidator.IsValidatorRunningAsync();
            var harmonyHealthy = await _harmonyValidator.IsValidatorRunningAsync();
            var celoHealthy = await _celoValidator.IsValidatorRunningAsync();
            var auroraHealthy = await _auroraValidator.IsValidatorRunningAsync();
            var evmosHealthy = await _evmosValidator.IsValidatorRunningAsync();
            var kavaHealthy = await _kavaValidator.IsValidatorRunningAsync();
            var metisHealthy = await _metisValidator.IsValidatorRunningAsync();
            var bobaHealthy = await _bobaValidator.IsValidatorRunningAsync();
            var baseHealthy = await _baseValidator.IsValidatorRunningAsync();
            var lineaHealthy = await _lineaValidator.IsValidatorRunningAsync();
            var scrollHealthy = await _scrollValidator.IsValidatorRunningAsync();
            var zkSyncEraHealthy = await _zkSyncEraValidator.IsValidatorRunningAsync();
            var polygonZkEvmHealthy = await _polygonZkEvmValidator.IsValidatorRunningAsync();
            var arbitrumNovaHealthy = await _arbitrumNovaValidator.IsValidatorRunningAsync();
            var mantleHealthy = await _mantleValidator.IsValidatorRunningAsync();
            var blastHealthy = await _blastValidator.IsValidatorRunningAsync();
            var modeHealthy = await _modeValidator.IsValidatorRunningAsync();
            var fraxHealthy = await _fraxValidator.IsValidatorRunningAsync();
            var liskHealthy = await _liskValidator.IsValidatorRunningAsync();
            var taikoHealthy = await _taikoValidator.IsValidatorRunningAsync();
            var immutableXHealthy = await _immutableXValidator.IsValidatorRunningAsync();
            var gnosisHealthy = await _gnosisValidator.IsValidatorRunningAsync();
            var klaytnHealthy = await _klaytnValidator.IsValidatorRunningAsync();
            var oasisHealthy = await _oasisValidator.IsValidatorRunningAsync();
            var fuseHealthy = await _fuseValidator.IsValidatorRunningAsync();
            var solanaHealthy = await _solanaValidator.IsValidatorRunningAsync();
            var cardanoHealthy = await _cardanoValidator.IsValidatorRunningAsync();
            var polkadotHealthy = await _polkadotValidator.IsValidatorRunningAsync();
            var cosmosHealthy = await _cosmosValidator.IsValidatorRunningAsync();
            var nearHealthy = await _nearValidator.IsValidatorRunningAsync();
            var aptosHealthy = await _aptosValidator.IsValidatorRunningAsync();
            var terraHealthy = await _terraValidator.IsValidatorRunningAsync();
            var algorandHealthy = await _algorandValidator.IsValidatorRunningAsync();
            var suiHealthy = await _suiValidator.IsValidatorRunningAsync();
            var hederaHealthy = await _hederaValidator.IsValidatorRunningAsync();
            var stellarHealthy = await _stellarValidator.IsValidatorRunningAsync();
            var rippleHealthy = await _rippleValidator.IsValidatorRunningAsync();
            var litecoinHealthy = await _litecoinValidator.IsValidatorRunningAsync();
            var bitcoinCashHealthy = await _bitcoinCashValidator.IsValidatorRunningAsync();
            var dogecoinHealthy = await _dogecoinValidator.IsValidatorRunningAsync();
            var zcashHealthy = await _zcashValidator.IsValidatorRunningAsync();
            var moneroHealthy = await _moneroValidator.IsValidatorRunningAsync();
            var dashHealthy = await _dashValidator.IsValidatorRunningAsync();
            var filecoinHealthy = await _filecoinValidator.IsValidatorRunningAsync();
            var kusamaHealthy = await _kusamaValidator.IsValidatorRunningAsync();
            var tezosHealthy = await _tezosValidator.IsValidatorRunningAsync();
            var flowHealthy = await _flowValidator.IsValidatorRunningAsync();
            var elrondHealthy = await _elrondValidator.IsValidatorRunningAsync();
            var zilliqaHealthy = await _zilliqaValidator.IsValidatorRunningAsync();
            var wavesHealthy = await _wavesValidator.IsValidatorRunningAsync();
            var neoHealthy = await _neoValidator.IsValidatorRunningAsync();
            var starknetHealthy = await _starknetValidator.IsValidatorRunningAsync();
            var loopringHealthy = await _loopringValidator.IsValidatorRunningAsync();
            var dyDxHealthy = await _dyDxValidator.IsValidatorRunningAsync();
            var polygonHermezHealthy = await _polygonHermezValidator.IsValidatorRunningAsync();
            var aztecHealthy = await _aztecValidator.IsValidatorRunningAsync();
            var fuelHealthy = await _fuelValidator.IsValidatorRunningAsync();
            var cartesiHealthy = await _cartesiValidator.IsValidatorRunningAsync();
            var skaleHealthy = await _skaleValidator.IsValidatorRunningAsync();
            var maticPlasmaHealthy = await _maticPlasmaValidator.IsValidatorRunningAsync();
            var omgNetworkHealthy = await _omgNetworkValidator.IsValidatorRunningAsync();
            var arbitrumOneHealthy = await _arbitrumOneValidator.IsValidatorRunningAsync();
            var optimismMainnetHealthy = await _optimismMainnetValidator.IsValidatorRunningAsync();
            var polygonPosHealthy = await _polygonPosValidator.IsValidatorRunningAsync();
            var xDaiHealthy = await _xDaiValidator.IsValidatorRunningAsync();
            var roninHealthy = await _roninValidator.IsValidatorRunningAsync();
            var internetComputerHealthy = await _internetComputerValidator.IsValidatorRunningAsync();
            var thetaHealthy = await _thetaValidator.IsValidatorRunningAsync();
            var veChainHealthy = await _veChainValidator.IsValidatorRunningAsync();
            var iotaHealthy = await _iotaValidator.IsValidatorRunningAsync();
            var ontologyHealthy = await _ontologyValidator.IsValidatorRunningAsync();
            var iconHealthy = await _iconValidator.IsValidatorRunningAsync();
            var qtumHealthy = await _qtumValidator.IsValidatorRunningAsync();
            var stratisHealthy = await _stratisValidator.IsValidatorRunningAsync();
            var liskL2Healthy = await _liskL2Validator.IsValidatorRunningAsync();
            var arkHealthy = await _arkValidator.IsValidatorRunningAsync();
            var nanoHealthy = await _nanoValidator.IsValidatorRunningAsync();
            var minaHealthy = await _minaValidator.IsValidatorRunningAsync();
            var kadenaHealthy = await _kadenaValidator.IsValidatorRunningAsync();
            var secretHealthy = await _secretValidator.IsValidatorRunningAsync();
            var injectiveHealthy = await _injectiveValidator.IsValidatorRunningAsync();
            var osmosisHealthy = await _osmosisValidator.IsValidatorRunningAsync();
            var thorchainHealthy = await _thorchainValidator.IsValidatorRunningAsync();
            var bitcoinCoreHealthy = await _bitcoinCoreValidator.IsValidatorRunningAsync();
            var bitcoinCashValidatorHealthy = await _bitcoinCashValidator.IsValidatorRunningAsync();
            var bitcoinSVHealthy = await _bitcoinSVValidator.IsValidatorRunningAsync();
            var bitcoinGoldHealthy = await _bitcoinGoldValidator.IsValidatorRunningAsync();
            var bitcoinDiamondHealthy = await _bitcoinDiamondValidator.IsValidatorRunningAsync();
            var bitcoinPrivateHealthy = await _bitcoinPrivateValidator.IsValidatorRunningAsync();
            var bitcoinZHealthy = await _bitcoinZValidator.IsValidatorRunningAsync();
            var bitcoinAtomHealthy = await _bitcoinAtomValidator.IsValidatorRunningAsync();
            var bitcoinRhodiumHealthy = await _bitcoinRhodiumValidator.IsValidatorRunningAsync();
            var bitcoinInterestHealthy = await _bitcoinInterestValidator.IsValidatorRunningAsync();
            var bitcoinHDHealthy = await _bitcoinHDValidator.IsValidatorRunningAsync();
            var bitcoinXHealthy = await _bitcoinXValidator.IsValidatorRunningAsync();
            var bitcoinPlusHealthy = await _bitcoinPlusValidator.IsValidatorRunningAsync();
            var bitcoinDarkHealthy = await _bitcoinDarkValidator.IsValidatorRunningAsync();
            var bitcoinFastHealthy = await _bitcoinFastValidator.IsValidatorRunningAsync();
            var bitcoinGreenHealthy = await _bitcoinGreenValidator.IsValidatorRunningAsync();
            var bitcoinRedHealthy = await _bitcoinRedValidator.IsValidatorRunningAsync();
            var bitcoinWhiteHealthy = await _bitcoinWhiteValidator.IsValidatorRunningAsync();
            var bitcoinBlueHealthy = await _bitcoinBlueValidator.IsValidatorRunningAsync();
            var bitcoinLightningHealthy = await _bitcoinLightningValidator.IsValidatorRunningAsync();
            var bitcoinSegwitHealthy = await _bitcoinSegwitValidator.IsValidatorRunningAsync();
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
            
            await _auditTrail.LogAsync("ValidatorHealthCheck", new 
            { 
<<<<<<< HEAD
                ethereumHealthy, 
                tronHealthy,
                polygonHealthy,
                bscHealthy,
                avalancheHealthy,
                arbitrumHealthy,
                bitcoinHealthy,
||||||| 5df19c0b
                ethereumHealthy, 
                tronHealthy,
                polygonHealthy,
                bscHealthy,
                avalancheHealthy,
                arbitrumHealthy,
=======
                ethereumHealthy, tronHealthy, polygonHealthy, bscHealthy, avalancheHealthy, arbitrumHealthy,
                fantomHealthy, cronosHealthy, moonbeamHealthy, optimismHealthy, moonriverHealthy, harmonyHealthy,
                celoHealthy, auroraHealthy, evmosHealthy, kavaHealthy, metisHealthy, bobaHealthy, baseHealthy,
                lineaHealthy, scrollHealthy, zkSyncEraHealthy, polygonZkEvmHealthy, arbitrumNovaHealthy,
                mantleHealthy, blastHealthy, modeHealthy, fraxHealthy, liskHealthy, taikoHealthy,
                immutableXHealthy, gnosisHealthy, klaytnHealthy, oasisHealthy, fuseHealthy, solanaHealthy,
                cardanoHealthy, polkadotHealthy, cosmosHealthy, nearHealthy, aptosHealthy, terraHealthy,
                algorandHealthy, suiHealthy, hederaHealthy, stellarHealthy, rippleHealthy, litecoinHealthy,
                bitcoinCashHealthy, dogecoinHealthy, zcashHealthy, moneroHealthy, dashHealthy, filecoinHealthy,
                kusamaHealthy, tezosHealthy, flowHealthy, elrondHealthy, zilliqaHealthy, wavesHealthy,
                neoHealthy, starknetHealthy, loopringHealthy, dyDxHealthy, polygonHermezHealthy, aztecHealthy,
                fuelHealthy, cartesiHealthy, skaleHealthy, maticPlasmaHealthy, omgNetworkHealthy,
                arbitrumOneHealthy, optimismMainnetHealthy, polygonPosHealthy, xDaiHealthy, roninHealthy,
                internetComputerHealthy, thetaHealthy, veChainHealthy, iotaHealthy, ontologyHealthy,
                iconHealthy, qtumHealthy, stratisHealthy, liskL2Healthy, arkHealthy, nanoHealthy,
                minaHealthy, kadenaHealthy, secretHealthy, injectiveHealthy, osmosisHealthy, thorchainHealthy,
                bitcoinCoreHealthy, bitcoinCashValidatorHealthy, bitcoinSVHealthy, bitcoinGoldHealthy, bitcoinDiamondHealthy,
                bitcoinPrivateHealthy, bitcoinZHealthy, bitcoinAtomHealthy, bitcoinRhodiumHealthy, bitcoinInterestHealthy,
                bitcoinHDHealthy, bitcoinXHealthy, bitcoinPlusHealthy, bitcoinDarkHealthy, bitcoinFastHealthy,
                bitcoinGreenHealthy, bitcoinRedHealthy, bitcoinWhiteHealthy, bitcoinBlueHealthy, bitcoinLightningHealthy, bitcoinSegwitHealthy,
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
                timestamp = DateTime.UtcNow 
            });

<<<<<<< HEAD
            return ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy && bitcoinHealthy;
||||||| 5df19c0b
            return ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy;
=======
            return ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy &&
                   fantomHealthy && cronosHealthy && moonbeamHealthy && optimismHealthy && moonriverHealthy && harmonyHealthy &&
                   celoHealthy && auroraHealthy && evmosHealthy && kavaHealthy && metisHealthy && bobaHealthy && baseHealthy &&
                   lineaHealthy && scrollHealthy && zkSyncEraHealthy && polygonZkEvmHealthy && arbitrumNovaHealthy &&
                   mantleHealthy && blastHealthy && modeHealthy && fraxHealthy && liskHealthy && taikoHealthy &&
                   immutableXHealthy && gnosisHealthy && klaytnHealthy && oasisHealthy && fuseHealthy && solanaHealthy &&
                   cardanoHealthy && polkadotHealthy && cosmosHealthy && nearHealthy && aptosHealthy && terraHealthy &&
                   algorandHealthy && suiHealthy && hederaHealthy && stellarHealthy && rippleHealthy && litecoinHealthy &&
                   bitcoinCashHealthy && dogecoinHealthy && zcashHealthy && moneroHealthy && dashHealthy && filecoinHealthy &&
                   kusamaHealthy && tezosHealthy && flowHealthy && elrondHealthy && zilliqaHealthy && wavesHealthy &&
                   neoHealthy && starknetHealthy && loopringHealthy && dyDxHealthy && polygonHermezHealthy && aztecHealthy &&
                   fuelHealthy && cartesiHealthy && skaleHealthy && maticPlasmaHealthy && omgNetworkHealthy &&
                   arbitrumOneHealthy && optimismMainnetHealthy && polygonPosHealthy && xDaiHealthy && roninHealthy &&
                   internetComputerHealthy && thetaHealthy && veChainHealthy && iotaHealthy && ontologyHealthy &&
                   iconHealthy && qtumHealthy && stratisHealthy && liskL2Healthy && arkHealthy && nanoHealthy &&
                   minaHealthy && kadenaHealthy && secretHealthy && injectiveHealthy && osmosisHealthy && thorchainHealthy &&
                   bitcoinCoreHealthy && bitcoinCashValidatorHealthy && bitcoinSVHealthy && bitcoinGoldHealthy && bitcoinDiamondHealthy &&
                   bitcoinPrivateHealthy && bitcoinZHealthy && bitcoinAtomHealthy && bitcoinRhodiumHealthy && bitcoinInterestHealthy &&
                   bitcoinHDHealthy && bitcoinXHealthy && bitcoinPlusHealthy && bitcoinDarkHealthy && bitcoinFastHealthy &&
                   bitcoinGreenHealthy && bitcoinRedHealthy && bitcoinWhiteHealthy && bitcoinBlueHealthy && bitcoinLightningHealthy && bitcoinSegwitHealthy;
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
        }

        public async Task<ValidatorHealthStatus> GetValidatorHealthStatusAsync()
        {
            var ethereumHealthy = await _ethereumValidator.IsValidatorRunningAsync();
            var tronHealthy = await _tronValidator.IsValidatorRunningAsync();
            var polygonHealthy = await _polygonValidator.IsValidatorRunningAsync();
            var bscHealthy = await _bscValidator.IsValidatorRunningAsync();
            var avalancheHealthy = await _avalancheValidator.IsValidatorRunningAsync();
            var arbitrumHealthy = await _arbitrumValidator.IsValidatorRunningAsync();
<<<<<<< HEAD
            var bitcoinHealthy = await _bitcoinValidator.IsValidatorRunningAsync();
||||||| 5df19c0b
=======
            var fantomHealthy = await _fantomValidator.IsValidatorRunningAsync();
            var cronosHealthy = await _cronosValidator.IsValidatorRunningAsync();
            var moonbeamHealthy = await _moonbeamValidator.IsValidatorRunningAsync();
            var optimismHealthy = await _optimismValidator.IsValidatorRunningAsync();
            var solanaHealthy = await _solanaValidator.IsValidatorRunningAsync();
            var cardanoHealthy = await _cardanoValidator.IsValidatorRunningAsync();
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a

            var status = new ValidatorHealthStatus
            {
                Ethereum = ethereumHealthy,
                Tron = tronHealthy,
                Polygon = polygonHealthy,
                BSC = bscHealthy,
                Avalanche = avalancheHealthy,
                Arbitrum = arbitrumHealthy,
<<<<<<< HEAD
                Bitcoin = bitcoinHealthy,
                OverallHealthy = ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy && bitcoinHealthy,
||||||| 5df19c0b
                OverallHealthy = ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy,
=======
                Fantom = fantomHealthy,
                Cronos = cronosHealthy,
                Moonbeam = moonbeamHealthy,
                Optimism = optimismHealthy,
                Solana = solanaHealthy,
                Cardano = cardanoHealthy,
                TotalValidators = 104,
                OverallHealthy = ethereumHealthy && tronHealthy && polygonHealthy && bscHealthy && avalancheHealthy && arbitrumHealthy &&
                                fantomHealthy && cronosHealthy && moonbeamHealthy && optimismHealthy && solanaHealthy && cardanoHealthy,
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
                Timestamp = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("ValidatorDetailedHealthCheck", status);

            return status;
        }
    }

    public class ValidatorHealthStatus
    {
        public bool Ethereum { get; set; }
        public bool Tron { get; set; }
        public bool Polygon { get; set; }
        public bool BSC { get; set; }
        public bool Avalanche { get; set; }
        public bool Arbitrum { get; set; }
<<<<<<< HEAD
        public bool Bitcoin { get; set; }
||||||| 5df19c0b
=======
        public bool Fantom { get; set; }
        public bool Cronos { get; set; }
        public bool Moonbeam { get; set; }
        public bool Optimism { get; set; }
        public bool Solana { get; set; }
        public bool Cardano { get; set; }
        public int TotalValidators { get; set; }
>>>>>>> 809ac84e22b92d9a3d9c20caa36ae4555a79767a
        public bool OverallHealthy { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
