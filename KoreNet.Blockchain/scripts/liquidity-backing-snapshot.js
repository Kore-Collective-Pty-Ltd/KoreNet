#!/usr/bin/env node
/**
 * Snapshot the real liquidity backing the master-wallet denominations:
 *  - KUSDv2 (KoreStableV2) total supply + balances at treasury / escrow /
 *    lock-mint bridge / M1 beneficiary wallets / multisigs
 *  - Legacy KUSD (V1) supply for completeness
 *  - MonetaryLayerV2 reserve + outstanding M1/M2 state (USD6 units)
 *  - Native-token balances of the same holders
 *
 * Emits JSON to deployments/liquidity-backing-<network>-<ts>.json
 */

const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

const ERC20 = [
    "function totalSupply() view returns (uint256)",
    "function balanceOf(address) view returns (uint256)",
    "function decimals() view returns (uint8)",
    "function symbol() view returns (string)"
];
const PAIR = [
    "function reserve0() view returns (uint256)",
    "function reserve1() view returns (uint256)",
    "function token0() view returns (address)",
    "function token1() view returns (address)",
    "function pairSymbol() view returns (string)",
    "function feeBps() view returns (uint16)",
    "function decimals() view returns (uint8)",
    "function symbol() view returns (string)"
];
const M1 = [
    "function totalReserveUsd6() view returns (uint256)",
    "function freeReserveUsd6() view returns (uint256)",
    "function outstandingM1Usd6() view returns (uint256)",
    "function outstandingM2Usd6() view returns (uint256)",
    "function collateralizationBps() view returns (uint256)",
    "function paused() view returns (bool)",
    "function m1() view returns (address)",
    "function m2() view returns (address)"
];

// Live addresses from the estate-deploy-evidence ConfigMap
// (namespace korechain-mainnet, genesis deploy 2026-10-03, blocks 1012-1017).
// The June "production" record describes the pre-genesis chain that was burnt
// and is NOT queried here.
// verifiedOnChain 2026-11-27 (chainId 7777): the pre-genesis estate below is
// largely burnt - spot checks show NO CODE at the old KUSDv2 0x4E46..., old
// EscrowVault 0x22eb..., old LockMintBridge 0x4dC7..., monetary layer, DEX
// pools, factory and reserve registry. Verified-live replacements applied:
//   EscrowVault -> 0x8dcB3Bb941949eD18682e46e16Cad88c72cD61ff (signerCount=2,
//     threshold=2, all assetEnabled()=false)
//   LockMintBridge -> 0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e (has code)
//   KUSDv2 key -> 0x6Bc64a1d9C066440Bd2dC2e1e0f1A584999651e7 (symbol()=KUSDv2,
//     6 decimals, totalSupply=0 - whether this is the intended KUSDv2 is
//     PENDING OWNER CONFIRMATION)
//   KUSD key -> 0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f (canonical KoreStable
//     KUSD, 18 decimals, totalSupply=10,000,000; registry-verified 2026-11-02)
// Remaining addresses kept for coverage; the script reports deployed:false
// for any address with no code.
const CHAIN = {
    korechain: {
        tokens: [
            { key: "KUSDv2", address: "0x6Bc64a1d9C066440Bd2dC2e1e0f1A584999651e7" },
            { key: "KUSD", address: "0x215B6fb3AbaA85Eb210Eb3990a326d939679Db4f" },
            { key: "KSOVv2", address: "0x572C02fdA78B51F6659c77A658f79E036171F74F" },
            { key: "wETH", address: "0x0b2987E86263593e72bAa18D80366D0cB8bE8eAe" },
            { key: "wKBTC", address: "0x1E402cBA54301C85e8A00c00240909A2D8dFdC8A" }
        ],
        dexPools: [
            { key: "KUSDv2-WETH", address: "0xa1Fe76C220117432a6bcD5902236e47df21B4d01" },
            { key: "KUSDv2-wKBTC", address: "0x8326446c5914b16eAB7FCFe7Cd6030C2a5e92187" },
            { key: "KUSDv2-KSOVv2", address: "0x034855030BaB3694d53f828edb5D384990b0E0FC" }
        ],
        monetary: "0xDB1f2eBAC21cF2Fc618a6e558D441b4561fa8A79",
        lockMintBridge: "0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e",
        holders: {
            koreTimelock_lockedReserve: "0x1169C36203d27FF1E58213974A5b9B3924CfD2f8",
            m1_economyFloat: "0x72Daff4107De07A01f5F84a6C72d91E9ed3e8E70",
            m1_africaAllocation: "0xa2208eE95201BEFBf7Ff1Cb36162Def1bA07CBad",
            m1_bankVaultSeeding: "0xF4437142Ef3af8678aaba6CA884b15C114eaB4De",
            koreVault: "0xd1121849527e5A0C7c848a2e30a0B7b9eF838EbA",
            escrowVault: "0x8dcB3Bb941949eD18682e46e16Cad88c72cD61ff",
            kusdv2_ksovv2_pair: "0x034855030BaB3694d53f828edb5D384990b0E0FC",
            cosignMultisig: "0xA1773235fF53DED0192C5405CD7DC4E73f62ea27"
        },
        masterWallets: ["0x838ed514cb404E5e08F130BFDb5498a31916d770",
                        "0xDDCF75BCC161e134f1f59d0dd578bf68b67d24aF"]
    },
    ethereum: {
        tokens: [
            { key: "KUSDv2", address: "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1" },
            { key: "KSOVv2", address: "0x5b61f82e9d8495dd33957D449746780348e3F50b" },
            { key: "wKUSDv2", address: "0x34f55e6Ab5cad63A6Bc54c7fc9009bfAB70e4810" }
        ],
        monetary: "0xb28c23931275AbA9C791Ee6Eaa7A0dEF168C01D3",
        lockMintBridge: "0x47ab5Ce1fBA3b429634Bfd51C35CdCcF51FfE8c4",
        uniV3Pools: [
            // RB-DEX-LIQUIDITY-USDT-V3-001 (executed 2026-10-20): 50M KUSDv2
            // single-sided offer, ticks 0..480, position NFT 1387303 (multisig).
            { key: "uniV3-KUSDv2-USDT-500", address: "0x4219457EF303F8d8ed3072E5BDDd7263FF5379B9",
              token0: "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1",
              token1: "0xdAC17F958D2ee523a2206206994597C13D831ec7" }
        ],
        holders: {
            koreTimelock: "0x618beba1bC37Aa5e05e2bc04Ba10f8FfaAaBE17f",
            lockMintBridge: "0x47ab5Ce1fBA3b429634Bfd51C35CdCcF51FfE8c4",
            kusdv2_ksovv2_pair: "0xF655502509fEC2D7D15bf7a361F990A037850a28",
            univ3_kusdv2_usdt_pool: "0x4219457EF303F8d8ed3072E5BDDd7263FF5379B9",
            cosignMultisig: "0xaF3e508335c7853BA433fA2543fA22db8cFbcec5",
            m1Admin: "0xEd157eFd7Bba38dB1e615409aD0125124D6ee49E",
            m1_economyFloat: "0x72Daff4107De07A01f5F84a6C72d91E9ed3e8E70",
            m1_africaAllocation: "0xa2208eE95201BEFBf7Ff1Cb36162Def1bA07CBad",
            m1_bankVaultSeeding: "0xF4437142Ef3af8678aaba6CA884b15C114eaB4De"
        },
        masterWallets: ["0xE428530DeE9925f697a2BF59A24cAB882AbA709e",
                        "0x7c32038230BD38Bcc075498b21542D30CeE9775D"]
    }
};

async function bal(addr) {
    return ethers.formatEther(await ethers.provider.getBalance(addr));
}

async function main() {
    const network = await ethers.provider.getNetwork();
    const name = network.name;
    const C = CHAIN[name];
    if (!C) throw new Error("unsupported network " + name);

    const out = {
        network: name, chainId: Number(network.chainId),
        generatedAt: new Date().toISOString(),
        tokens: {}, monetary: {}, native: {}, holders: C.holders
    };

    // ── Tokens (supply + per-holder balances) ─────────────────────────
    const holderAddrs = Object.entries(C.holders);
    for (const t of C.tokens) {
        const code = await ethers.provider.getCode(t.address);
        if (code === "0x") { out.tokens[t.key] = { address: t.address, deployed: false }; continue; }
        const c = new ethers.Contract(t.address, ERC20, ethers.provider);
        const dec = Number(await c.decimals());
        const fmt = (v) => ethers.formatUnits(v, dec);
        const entry = {
            address: t.address, deployed: true, symbol: await c.symbol(), decimals: dec,
            totalSupply: fmt(await c.totalSupply()), balances: {}
        };
        for (const [hk, ha] of holderAddrs)
            entry.balances[hk] = fmt(await c.balanceOf(ha));
        for (const mw of C.masterWallets)
            entry.balances[`masterWallet:${mw.slice(0, 8)}`] = fmt(await c.balanceOf(mw));
        out.tokens[t.key] = entry;
    }

    // ── DEX pools (PrivateKoreLiquidityPair reserves) ─────────────────
    out.dexPools = {};
    for (const dp of C.dexPools || []) {
        const code2 = await ethers.provider.getCode(dp.address);
        if (code2 === "0x") { out.dexPools[dp.key] = { address: dp.address, deployed: false }; continue; }
        const pc = new ethers.Contract(dp.address, PAIR, ethers.provider);
        const t0 = await pc.token0(), t1 = await pc.token1();
        const sym = async (a) => { try { return await new ethers.Contract(a, PAIR, ethers.provider).symbol(); } catch { return a.slice(0, 10); } };
        const dec = async (a) => { try { return Number(await new ethers.Contract(a, PAIR, ethers.provider).decimals()); } catch { return 18; } };
        out.dexPools[dp.key] = {
            address: dp.address, deployed: true,
            pairSymbol: await pc.pairSymbol(), feeBps: Number(await pc.feeBps()),
            token0: t0, token0Symbol: await sym(t0),
            reserve0: ethers.formatUnits(await pc.reserve0(), await dec(t0)),
            token1: t1, token1Symbol: await sym(t1),
            reserve1: ethers.formatUnits(await pc.reserve1(), await dec(t1))
        };
    }

    // ── Uniswap V3 pools (public venues) ──────────────────────────────
    out.uniV3Pools = {};
    const UV3 = [
        "function slot0() view returns (uint160,int24,uint16,uint16,uint16,uint8,bool)",
        "function liquidity() view returns (uint128)"
    ];
    for (const vp of C.uniV3Pools || []) {
        const code3 = await ethers.provider.getCode(vp.address);
        if (code3 === "0x") { out.uniV3Pools[vp.key] = { address: vp.address, deployed: false }; continue; }
        const vc = new ethers.Contract(vp.address, UV3, ethers.provider);
        const s0 = await vc.slot0();
        const balOf = async (a) => {
            const t = new ethers.Contract(a, ERC20, ethers.provider);
            return ethers.formatUnits(await t.balanceOf(vp.address), Number(await t.decimals()));
        };
        out.uniV3Pools[vp.key] = {
            address: vp.address, deployed: true,
            token0: vp.token0, token1: vp.token1,
            balance0: await balOf(vp.token0), balance1: await balOf(vp.token1),
            tick: Number(s0[1]), sqrtPriceX96: s0[0].toString(),
            activeLiquidity: (await vc.liquidity()).toString(),
            note: "balance0 is the standing offer; activeLiquidity=0 means offer is out-of-range above spot"
        };
    }

    // ── MonetaryLayerV2 (M1 reserve engine) ───────────────────────────
    const code = await ethers.provider.getCode(C.monetary);
    if (code !== "0x") {
        const m1 = new ethers.Contract(C.monetary, M1, ethers.provider);
        const usd6 = (v) => Number(v) / 1e6;
        try {
            out.monetary = {
                address: C.monetary,
                totalReserveUsd: usd6(await m1.totalReserveUsd6()),
                freeReserveUsd: usd6(await m1.freeReserveUsd6()),
                outstandingM1Usd: usd6(await m1.outstandingM1Usd6()),
                outstandingM2Usd: usd6(await m1.outstandingM2Usd6()),
                collateralizationBps: Number(await m1.collateralizationBps()),
                paused: await m1.paused(),
                m1Token: await m1.m1(), m2Token: await m1.m2()
            };
        } catch (e) { out.monetary = { address: C.monetary, error: e.message.slice(0, 200) }; }
    } else out.monetary = { address: C.monetary, deployed: false };

    // ── Native balances ───────────────────────────────────────────────
    for (const [hk, ha] of holderAddrs) out.native[hk] = await bal(ha);
    out.native.masterWallets = {};
    for (const mw of C.masterWallets) out.native.masterWallets[mw] = await bal(mw);
    if (C.lockMintBridge) out.native.lockMintBridge = await bal(C.lockMintBridge);

    const p = path.join(__dirname, "..", "deployments", `liquidity-backing-${name}-${Date.now()}.json`);
    fs.writeFileSync(p, JSON.stringify(out, null, 2));
    console.log(JSON.stringify(out, null, 2));
}
main().then(() => process.exit(0)).catch(e => { console.error(e.message); process.exit(1); });
