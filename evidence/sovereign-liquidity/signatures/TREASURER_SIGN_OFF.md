# Treasurer Sign-Off - Sovereign Multi-Chain Liquidity

> Document ID: SL-SIGN-TREASURER-v1 \| Policy: 1.0.0 \| DA-HVP-001-PROD aligned

## Document control

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Correlation ID</strong></p>
</blockquote></th>
<th></th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>Approval window</strong></p>
</blockquote></td>
<td></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Pack preflight ref</strong></p>
</blockquote></td>
<td><blockquote>
<p>sl-preflight-20260613-482917</p>
</blockquote></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Governance</strong></p>
</blockquote></td>
<td><blockquote>
<p>2-of-3 multisig - Treasurer role</p>
</blockquote></td>
</tr>
</tbody>
</table>

## Role attestation

> I hold the Treasurer role for Vault VII - IX allocations, reserve backing, and exchange exposure caps.

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Signer name</strong></p>
</blockquote></th>
<th>Guy R Vandal</th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>Signer ID</strong></p>
</blockquote></td>
<td></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Organisation</strong></p>
</blockquote></td>
<td>Kore Nation</td>
</tr>
<tr>
<td><blockquote>
<p><strong>Date / time (UTC)</strong></p>
</blockquote></td>
<td>13 June 2026 18:10</td>
</tr>
<tr>
<td><blockquote>
<p><strong>Signature</strong></p>
</blockquote></td>
<td><img src="media/image1.jpeg" style="width:2.92708in;height:0.5in" /></td>
</tr>
</tbody>
</table>

## Phase A

| **Checkpoint** | **Evidence artifact** | **SHA-256** | **Reviewed** | **Sign date** | **Notes** |
|----|----|----|----|----|----|
| A3 | pool-catalogue-v1.jso | n | Yes / No |  |  |
| A5 | exchange-envelope-v | 1.json | Yes / No |  |  |

> CEX caps: Kraken 40% \| Bybit 35% \| Total 60% \| Internal pool min 40% RG-A1, RG-A2, RG-A5 - Green / HOLD
>
> **Phase B (quorum: Operator + Treasurer)**

<table style="width:90%;">
<colgroup>
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
</colgroup>
<thead>
<tr>
<th><strong>Checkpoint</strong></th>
<th><strong>Evidence artifact</strong></th>
<th><strong>SHA-256</strong></th>
<th><strong>Reviewed</strong></th>
<th><strong>Sign date</strong></th>
<th><strong>Notes</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td>B4</td>
<td>multisig-binding-v1.jso</td>
<td><blockquote>
<p>n</p>
</blockquote></td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>B5</td>
<td>kbtc-governance-v1.js</td>
<td><blockquote>
<p>on</p>
</blockquote></td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
</tbody>
</table>

> **Phase C (quorum: Treasurer + Commander)**

<table style="width:90%;">
<colgroup>
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
</colgroup>
<thead>
<tr>
<th><strong>Checkpoint</strong></th>
<th><strong>Evidence artifact</strong></th>
<th><strong>SHA-256</strong></th>
<th><strong>Reviewed</strong></th>
<th><strong>Sign date</strong></th>
<th><strong>Notes</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td>C1</td>
<td>seed-authorisation-v1</td>
<td>.json</td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>C2</td>
<td>pricing-assumptions-v</td>
<td>1.json</td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>C3</td>
<td>treasury-ownership-v1</td>
<td><blockquote>
<p>.json</p>
</blockquote></td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>C4</td>
<td>kbtc-mint-v1.json</td>
<td></td>
<td>Yes / No</td>
<td></td>
<td>if applicable</td>
</tr>
<tr>
<td>C5</td>
<td>deployed-vs-reserved</td>
<td>-v1.json</td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
</tbody>
</table>

> Post-C state: AVAILABLE (not SPENDABLE) - Confirmed Yes/No RG-C1 through RG-C5

## Phase D

<table style="width:90%;">
<colgroup>
<col style="width: 15%" />
<col style="width: 7%" />
<col style="width: 7%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
</colgroup>
<thead>
<tr>
<th><strong>Checkpoint</strong></th>
<th colspan="2"><strong>Evidence artifact</strong></th>
<th><strong>SHA-256</strong></th>
<th><strong>Reviewed</strong></th>
<th><strong>Sign date</strong></th>
<th><strong>Notes</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td>D2</td>
<td colspan="2">vault-x-allocation-v1.js</td>
<td><blockquote>
<p>on</p>
</blockquote></td>
<td>Yes / No</td>
<td></td>
<td>escrow allocation</td>
</tr>
<tr>
<td colspan="2"><blockquote>
<p><strong>Escrow ZAR equivalent</strong></p>
</blockquote></td>
<td colspan="5"></td>
</tr>
<tr>
<td colspan="2"><blockquote>
<p><strong>SL band B1 - B4</strong></p>
</blockquote></td>
<td colspan="5"></td>
</tr>
<tr>
<td colspan="2"><blockquote>
<p><strong>Within authority</strong></p>
</blockquote></td>
<td colspan="5"><blockquote>
<p>Yes / No</p>
</blockquote></td>
</tr>
</tbody>
</table>

> **Phase E (quorum: Commander + Treasurer)**

<table style="width:90%;">
<colgroup>
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
<col style="width: 15%" />
</colgroup>
<thead>
<tr>
<th><strong>Checkpoint</strong></th>
<th><strong>Evidence artifact</strong></th>
<th><strong>SHA-256</strong></th>
<th><strong>Reviewed</strong></th>
<th><strong>Sign date</strong></th>
<th><strong>Notes</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td>E6</td>
<td>go-live-reconciliation-v</td>
<td><blockquote>
<p>1.json</p>
</blockquote></td>
<td>Yes / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>E7</td>
<td>go-live-arming-v1.json</td>
<td></td>
<td>Yes / No</td>
<td></td>
<td>joint Commander</td>
</tr>
</tbody>
</table>

> Vault reconciliation VII / VIII / IX / X - MATCH Yes/No per vault
>
> Withdrawal tiers SL-B1 R1M \| B2 R10M \| B3 R25M \| B3-X R50M \| B4 + CFO

## SPENDABLE co-authorisation (E7)

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Co-authorise SPENDABLE</strong></p>
</blockquote></th>
<th><blockquote>
<p><mark>Yes</mark> / No</p>
</blockquote></th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>If No, HOLD code</strong></p>
</blockquote></td>
<td></td>
</tr>
</tbody>
</table>

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Treasurer name</strong></p>
</blockquote></th>
<th><strong>Guy R Vandal</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>Treasurer signature</strong></p>
</blockquote></td>
<td><img src="media/image2.jpeg" style="width:3.78125in;height:0.64583in" /></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Date / time (UTC)</strong></p>
</blockquote></td>
<td><strong>13 June 2026 18:10</strong></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Multisig tx ref (E7)</strong></p>
</blockquote></td>
<td></td>
</tr>
</tbody>
</table>

## Reconciliation / HOLD authority {#reconciliation-hold-authority}

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Acknowledged</strong></p>
</blockquote></th>
<th><strong>Millicent Bozeman</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>Signature</strong></p>
</blockquote></td>
<td><img src="media/image3.png" style="width:2.31042in;height:0.83333in" alt="A black background with a black square AI-generated content may be incorrect." /></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Date</strong></p>
</blockquote></td>
<td><strong>13 June 2026 18:12</strong></td>
</tr>
</tbody>
</table>

> File signed PDF to evidence/sovereign-liquidity/signatures/. Update matching JSON approval records. Do not include PII or secrets.
