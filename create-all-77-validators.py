#!/usr/bin/env python3
"""
Create All 77 Additional Validator Services
Generates validator service files for all 77 new blockchain networks
"""

import os

validators = [
    {
        "name": "Moonriver",
        "type": "EVM",
        "rpc": "https://rpc.api.moonriver.moonbeam.network",
        "usdt": "0xB44a9B6905aF7c801311e8F4E76932ee959c663C",
    },
    {
        "name": "Harmony",
        "type": "EVM",
        "rpc": "https://api.harmony.one",
        "usdt": "0x3C2B8Be99c50593081EAA2A724F0B8285F5aba8f",
    },
    {
        "name": "Celo",
        "type": "EVM",
        "rpc": "https://forno.celo.org",
        "usdt": "0x48065fbBE25f71C9282ddf5e1cD6D6A887483D5e",
    },
    {
        "name": "Aurora",
        "type": "EVM",
        "rpc": "https://mainnet.aurora.dev",
        "usdt": "0x4988a896b1227218e4A686fdE5EabdcAbd91571f",
    },
    {
        "name": "Evmos",
        "type": "EVM",
        "rpc": "https://eth.bd.evmos.org:8545",
        "usdt": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
    },
    {
        "name": "Kava",
        "type": "EVM",
        "rpc": "https://evm.kava.io",
        "usdt": "0x919C1c267BC06a7039e03fcc2eF738525769109c",
    },
    {
        "name": "Metis",
        "type": "EVM",
        "rpc": "https://andromeda.metis.io/?owner=1088",
        "usdt": "0xbB06DCA3AE6887fAbF931640f67cab3e3a16F4dC",
    },
    {
        "name": "Boba",
        "type": "EVM",
        "rpc": "https://mainnet.boba.network",
        "usdt": "0x5DE1677344D3Cb0D7D465c10b72A8f60699C062d",
    },
    {
        "name": "Base",
        "type": "EVM",
        "rpc": "https://mainnet.base.org",
        "usdt": "0xfde4C96c8593536E31F229EA8f37b2ADa2699bb2",
    },
    {
        "name": "Linea",
        "type": "EVM",
        "rpc": "https://rpc.linea.build",
        "usdt": "0xA219439258ca9da29E9Cc4cE5596924745e12B93",
    },
    {
        "name": "Scroll",
        "type": "EVM",
        "rpc": "https://rpc.scroll.io",
        "usdt": "0xf55BEC9cafDbE8730f096Aa55dad6D22d44099Df",
    },
    {
        "name": "ZkSyncEra",
        "type": "EVM",
        "rpc": "https://mainnet.era.zksync.io",
        "usdt": "0x493257fD37EDB34451f62EDf8D2a0C418852bA4C",
    },
    {
        "name": "PolygonZkEvm",
        "type": "EVM",
        "rpc": "https://zkevm-rpc.com",
        "usdt": "0x1E4a5963aBFD975d8c9021ce480b42188849D41d",
    },
    {
        "name": "ArbitrumNova",
        "type": "EVM",
        "rpc": "https://nova.arbitrum.io/rpc",
        "usdt": "0x750ba8b76187092B0D1E87E28daaf484d1b5273b",
    },
    {
        "name": "Mantle",
        "type": "EVM",
        "rpc": "https://rpc.mantle.xyz",
        "usdt": "0x201EBa5CC46D216Ce6DC03F6a759e8E766e956aE",
    },
    {
        "name": "Blast",
        "type": "EVM",
        "rpc": "https://rpc.blast.io",
        "usdt": "0x4300000000000000000000000000000000000003",
    },
    {
        "name": "Mode",
        "type": "EVM",
        "rpc": "https://mainnet.mode.network",
        "usdt": "0xd988097fb8612cc24eeC14542bC03424c656005f",
    },
    {
        "name": "Frax",
        "type": "EVM",
        "rpc": "https://rpc.frax.com",
        "usdt": "0xFc00000000000000000000000000000000000001",
    },
    {
        "name": "Lisk",
        "type": "EVM",
        "rpc": "https://rpc.api.lisk.com",
        "usdt": "0x05D032ac25d322df992303dCa074EE7392C117b9",
    },
    {
        "name": "Taiko",
        "type": "EVM",
        "rpc": "https://rpc.mainnet.taiko.xyz",
        "usdt": "0x07d83526730c7438048D55A4fc0b850e14612bb1",
    },
    {
        "name": "ImmutableX",
        "type": "EVM",
        "rpc": "https://rpc.immutable.com",
        "usdt": "0x3B2d8A1931736Fc321C24864BceEe981B11c3c57",
    },
    {
        "name": "Gnosis",
        "type": "EVM",
        "rpc": "https://rpc.gnosischain.com",
        "usdt": "0x4ECaBa5870353805a9F068101A40E0f32ed605C6",
    },
    {
        "name": "Klaytn",
        "type": "EVM",
        "rpc": "https://public-node-api.klaytnapi.com/v1/cypress",
        "usdt": "0xcee8faf64bb97a73bb51e115aa89c17ffa8dd167",
    },
    {
        "name": "Oasis",
        "type": "EVM",
        "rpc": "https://emerald.oasis.dev",
        "usdt": "0xdC19A122e268128B5eE20366299fc7b5b199C8e3",
    },
    {
        "name": "Fuse",
        "type": "EVM",
        "rpc": "https://rpc.fuse.io",
        "usdt": "0xFaDbBF8Ce7D5b7041bE672561bbA99f79c532e10",
    },
    {"name": "Terra", "type": "NonEVM", "rpc": "https://lcd.terra.dev", "usdt": ""},
    {
        "name": "Algorand",
        "type": "NonEVM",
        "rpc": "https://mainnet-api.algonode.cloud",
        "usdt": "",
    },
    {
        "name": "Sui",
        "type": "NonEVM",
        "rpc": "https://fullnode.mainnet.sui.io",
        "usdt": "",
    },
    {
        "name": "Hedera",
        "type": "NonEVM",
        "rpc": "https://mainnet-public.mirrornode.hedera.com",
        "usdt": "",
    },
    {
        "name": "Stellar",
        "type": "NonEVM",
        "rpc": "https://horizon.stellar.org",
        "usdt": "",
    },
    {"name": "Ripple", "type": "NonEVM", "rpc": "https://xrplcluster.com", "usdt": ""},
    {
        "name": "Litecoin",
        "type": "NonEVM",
        "rpc": "https://api.blockcypher.com/v1/ltc/main",
        "usdt": "",
    },
    {
        "name": "BitcoinCash",
        "type": "NonEVM",
        "rpc": "https://api.blockcypher.com/v1/bch/main",
        "usdt": "",
    },
    {
        "name": "Dogecoin",
        "type": "NonEVM",
        "rpc": "https://api.blockcypher.com/v1/doge/main",
        "usdt": "",
    },
    {"name": "Zcash", "type": "NonEVM", "rpc": "https://api.zcha.in", "usdt": ""},
    {
        "name": "Monero",
        "type": "NonEVM",
        "rpc": "https://node.moneroworld.com:18089",
        "usdt": "",
    },
    {
        "name": "Dash",
        "type": "NonEVM",
        "rpc": "https://api.blockcypher.com/v1/dash/main",
        "usdt": "",
    },
    {
        "name": "Filecoin",
        "type": "NonEVM",
        "rpc": "https://api.node.glif.io",
        "usdt": "",
    },
    {
        "name": "Kusama",
        "type": "NonEVM",
        "rpc": "wss://kusama-rpc.polkadot.io",
        "usdt": "",
    },
    {
        "name": "Tezos",
        "type": "NonEVM",
        "rpc": "https://mainnet.api.tez.ie",
        "usdt": "",
    },
    {
        "name": "Flow",
        "type": "NonEVM",
        "rpc": "https://rest-mainnet.onflow.org",
        "usdt": "",
    },
    {
        "name": "Elrond",
        "type": "NonEVM",
        "rpc": "https://gateway.multiversx.com",
        "usdt": "",
    },
    {"name": "Zilliqa", "type": "NonEVM", "rpc": "https://api.zilliqa.com", "usdt": ""},
    {
        "name": "Waves",
        "type": "NonEVM",
        "rpc": "https://nodes.wavesnodes.com",
        "usdt": "",
    },
    {
        "name": "Neo",
        "type": "NonEVM",
        "rpc": "https://mainnet1.neo.coz.io:443",
        "usdt": "",
    },
    {
        "name": "Starknet",
        "type": "NonEVM",
        "rpc": "https://alpha-mainnet.starknet.io",
        "usdt": "",
    },
    {
        "name": "Loopring",
        "type": "EVM",
        "rpc": "https://api3.loopring.io",
        "usdt": "0x0000000000000000000000000000000000000000",
    },
    {"name": "DyDx", "type": "NonEVM", "rpc": "https://api.dydx.exchange", "usdt": ""},
    {
        "name": "PolygonHermez",
        "type": "EVM",
        "rpc": "https://rpc.hermez.io",
        "usdt": "0x1E4a5963aBFD975d8c9021ce480b42188849D41d",
    },
    {"name": "Aztec", "type": "NonEVM", "rpc": "https://api.aztec.network", "usdt": ""},
    {
        "name": "Fuel",
        "type": "NonEVM",
        "rpc": "https://mainnet.fuel.network",
        "usdt": "",
    },
    {
        "name": "Cartesi",
        "type": "EVM",
        "rpc": "https://rpc.cartesi.io",
        "usdt": "0x0000000000000000000000000000000000000000",
    },
    {
        "name": "Skale",
        "type": "EVM",
        "rpc": "https://mainnet.skalenodes.com",
        "usdt": "0x0000000000000000000000000000000000000000",
    },
    {
        "name": "MaticPlasma",
        "type": "EVM",
        "rpc": "https://rpc-mainnet.matic.network",
        "usdt": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
    },
    {
        "name": "OmgNetwork",
        "type": "EVM",
        "rpc": "https://mainnet.omg.network",
        "usdt": "0x0000000000000000000000000000000000000000",
    },
    {
        "name": "ArbitrumOne",
        "type": "EVM",
        "rpc": "https://arb1.arbitrum.io/rpc",
        "usdt": "0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9",
    },
    {
        "name": "OptimismMainnet",
        "type": "EVM",
        "rpc": "https://mainnet.optimism.io",
        "usdt": "0x94b008aA00579c1307B0EF2c499aD98a8ce58e58",
    },
    {
        "name": "PolygonPos",
        "type": "EVM",
        "rpc": "https://polygon-rpc.com",
        "usdt": "0xc2132D05D31c914a87C6611C10748AEb04B58e8F",
    },
    {
        "name": "XDai",
        "type": "EVM",
        "rpc": "https://rpc.xdaichain.com",
        "usdt": "0x4ECaBa5870353805a9F068101A40E0f32ed605C6",
    },
    {
        "name": "Ronin",
        "type": "EVM",
        "rpc": "https://api.roninchain.com/rpc",
        "usdt": "0x0B7007c13325C48911F73A2daD5FA5dCBf808aDc",
    },
    {
        "name": "InternetComputer",
        "type": "NonEVM",
        "rpc": "https://ic0.app",
        "usdt": "",
    },
    {
        "name": "Theta",
        "type": "EVM",
        "rpc": "https://eth-rpc-api.thetatoken.org/rpc",
        "usdt": "0x0000000000000000000000000000000000000000",
    },
    {
        "name": "VeChain",
        "type": "NonEVM",
        "rpc": "https://mainnet.veblocks.net",
        "usdt": "",
    },
    {
        "name": "Iota",
        "type": "NonEVM",
        "rpc": "https://chrysalis-nodes.iota.org",
        "usdt": "",
    },
    {
        "name": "Ontology",
        "type": "NonEVM",
        "rpc": "https://dappnode1.ont.io:20336",
        "usdt": "",
    },
    {
        "name": "Icon",
        "type": "NonEVM",
        "rpc": "https://ctz.solidwallet.io/api/v3",
        "usdt": "",
    },
    {
        "name": "Qtum",
        "type": "EVM",
        "rpc": "https://mainnet.qtum.org",
        "usdt": "0x0000000000000000000000000000000000000000",
    },
    {
        "name": "Stratis",
        "type": "NonEVM",
        "rpc": "https://api.stratisplatform.com",
        "usdt": "",
    },
    {
        "name": "LiskL2",
        "type": "EVM",
        "rpc": "https://rpc.api.lisk.com",
        "usdt": "0x05D032ac25d322df992303dCa074EE7392C117b9",
    },
    {"name": "Ark", "type": "NonEVM", "rpc": "https://api.ark.io", "usdt": ""},
    {"name": "Nano", "type": "NonEVM", "rpc": "https://mynano.ninja/api", "usdt": ""},
    {
        "name": "Mina",
        "type": "NonEVM",
        "rpc": "https://proxy.berkeley.minaexplorer.com",
        "usdt": "",
    },
    {"name": "Kadena", "type": "NonEVM", "rpc": "https://api.chainweb.com", "usdt": ""},
    {
        "name": "Secret",
        "type": "NonEVM",
        "rpc": "https://lcd.secret.express",
        "usdt": "",
    },
    {
        "name": "Injective",
        "type": "NonEVM",
        "rpc": "https://lcd.injective.network",
        "usdt": "",
    },
    {
        "name": "Osmosis",
        "type": "NonEVM",
        "rpc": "https://lcd.osmosis.zone",
        "usdt": "",
    },
    {
        "name": "Thorchain",
        "type": "NonEVM",
        "rpc": "https://thornode.ninerealms.com",
        "usdt": "",
    },
]


def create_validator_service(validator):
    name = validator["name"]
    validator_type = validator["type"]
    rpc_url = validator["rpc"]
    usdt_contract = validator["usdt"]

    if validator_type == "EVM":
        base_class = "BaseEVMValidatorService"
        constructor_params = f'configuration["KoreChain:Validators:{name}:NodeUrl"] ?? "{rpc_url}",\n                   configuration["KoreChain:Validators:{name}:PrivateKey"]'
        transaction_method = f'return await CreateStandardEVMTransaction(toAddress, amount, currency, "{usdt_contract}");'
    else:
        base_class = "BaseNonEVMValidatorService"
        constructor_params = f'"{name}"'
        transaction_method = (
            "return await CreateMockTransaction(toAddress, amount, currency);"
        )

    content = f"""using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;

namespace KoreChain.Validators.Services
{{
    public interface I{name}ValidatorService
    {{
        Task<ValidatorTransactionResult> Create{name}TransactionAsync(string toAddress, double amount, string currency);
        Task<ValidatorTransactionResult> ValidateTransactionAsync(string txHash);
        Task<bool> IsValidatorRunningAsync();
    }}

    public class {name}ValidatorService : {base_class}, I{name}ValidatorService
    {{"""

    if validator_type == "EVM" and usdt_contract:
        content += f"""
        private readonly string _usdtContractAddress = "{usdt_contract}";
"""

    content += f"""
        public {name}ValidatorService(IAuditTrail auditTrail, IConfiguration configuration, IEncryptionService encryption)
            : base(auditTrail, configuration, encryption, {constructor_params})
        {{
        }}

        public async Task<ValidatorTransactionResult> Create{name}TransactionAsync(string toAddress, double amount, string currency)
        {{
            {transaction_method}
        }}
    }}
}}
"""

    filename = f"/home/ubuntu/repos/KoreNet/KoreChain.Validators/Services/{name}ValidatorService.cs"
    with open(filename, "w") as f:
        f.write(content)

    print(f"Created {filename}")


def main():
    print("Creating 77 additional validator services...")

    for validator in validators:
        create_validator_service(validator)

    print(f"\n✅ Successfully created {len(validators)} validator services!")
    print("Total validators: 6 (existing) + 77 (new) = 83 validators")


if __name__ == "__main__":
    main()
