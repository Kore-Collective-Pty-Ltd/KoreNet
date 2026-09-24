# Token Snapshot & Mint Targets (2026-06-11)

## Network Context

- Network: `korechain-production`
- Chain ID: `7777`
- RPC: `https://rpc.korenet.cloud`
- Snapshot wallet: `0x5b73C48d5829F8454B4f7087535480B55EA1Fc25`

## Targets

- Minimum target per token: **10,000,000**
- Ideal target per token: **1,000,000,000**

## Snapshot + Mint Deltas

| Token | Contract | Current Snapshot | Mint to 10M | Mint to 1B |
| --- | --- | ---: | ---: | ---: |
| KBOND | `0x809d550fca64d94Bd9F66E60752A544199cfAC3D` | 10,000 | 9,990,000 | 999,990,000 |
| KUBI | `0x1291Be112d480055DaFd8a610b7d1e203891C274` | 10,000 | 9,990,000 | 999,990,000 |
| KCARD | `0xb7278A61aa25c888815aFC32Ad3cC52fF24fE575` | 10,000 | 9,990,000 | 999,990,000 |
| KORE | `0x82e01223d51Eb87e16A03E24687EDF0F294da6f1` | 10,000 | 9,990,000 | 999,990,000 |
| KSILVER | `0x7969c5eD335650692Bc04293B07F5BF2e7A673C0` | 10,000 | 9,990,000 | 999,990,000 |
| KSOV | `0xc351628EB244ec633d5f21fBD6621e1a683B1181` | 10,000 | 9,990,000 | 999,990,000 |
| KMIRROR | `0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc` | 10,000 | 9,990,000 | 999,990,000 |
| KDAO | `0xB0D4afd8879eD9F52b28595d31B441D079B2Ca07` | 10,000 | 9,990,000 | 999,990,000 |
| wKBTC | `0x922D6956C99E12DFeB3224DEA977D0939758A1Fe` | 6,250 | 9,993,750 | 999,993,750 |
| KGOLD | `0x1fA02b2d6A771842690194Cf62D91bdd92BfE28d` | 10,000 | 9,990,000 | 999,990,000 |
| KTLOCK | `0x04C89607413713Ec9775E14b954286519d836FEf` | 10,000 | 9,990,000 | 999,990,000 |
| KUSDv2 (M1/DC) | `0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512` | 1,010,000 (total supply snapshot) | 8,990,000 | 998,990,000 |
| KUSD (legacy) | `0x959922bE3CAee4b8Cd9a407cc3ac1C251C2007B1` | 1,000,000 (total supply snapshot) | 9,000,000 | 999,000,000 |
| KSOVv2 | `0x5FC8d32690cc91D4c39d9d3abcBD16989F875707` | 10,000 (supply snapshot) | 9,990,000 | 999,990,000 |

## Notes

1. This file is a **snapshot + target plan** from deployment artifacts currently in repo.
2. `wKBTC` has address mismatch across some deployment snapshots; this plan uses the KoreSafe snapshot address.
3. `DC` currently maps to the same contract as `KUSDv2` in the active registry.
4. Amounts are whole-token deltas; execution scripts must convert by token decimals.
