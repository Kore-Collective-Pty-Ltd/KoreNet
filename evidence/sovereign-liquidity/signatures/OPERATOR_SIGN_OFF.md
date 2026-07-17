# Operator Sign-Off - Sovereign Multi-Chain Liquidity

> Document ID: SL-SIGN-OPERATOR-v1 \| Policy: 1.0.0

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
<p>2-of-3 multisig - Operator role</p>
</blockquote></td>
</tr>
</tbody>
</table>

## Role attestation

> I hold the Operator role for technical readiness, deployment integrity, and bridge/pool configuration.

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
<th>Millicent E Bozeman</th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>Signer ID</strong></p>
</blockquote></td>
<td><blockquote>
<p><img src="media/image1.png" style="width:2.21636in;height:0.59423in" alt="A black background with a black square AI-generated content may be incorrect." /></p>
</blockquote></td>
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
<td>13 June 2026 18:22</td>
</tr>
<tr>
<td><blockquote>
<p><strong>Signature</strong></p>
</blockquote></td>
<td></td>
</tr>
</tbody>
</table>

> **Phase A (quorum: Commander + Operator)**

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
<td>A4</td>
<td>bridge-escrow-design</td>
<td>-v1.pdf</td>
<td><mark>Yes</mark> / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>A7</td>
<td>TREASURY_DASHBO</td>
<td><blockquote>
<p>ARD_SPEC.md</p>
</blockquote></td>
<td><mark>Yes</mark> / No</td>
<td></td>
<td></td>
</tr>
<tr>
<td>A8</td>
<td>multisig-roster-v1.json</td>
<td></td>
<td><mark>Yes</mark> / No</td>
<td></td>
<td>joint Commander</td>
</tr>
</tbody>
</table>

> Dependencies: Vault paths, PNR fail-closed - Validated Yes/No RG-A3 Key ceremony - Green / BLOCK
>
> **Phase B (quorum: Operator + Treasurer)**

| **Checkpoint** | **Evidence artifact** | **SHA-256** | **Reviewed** | **Sign date** | **Notes** |
|----|----|----|----|----|----|
| B1 | contract-manifest-v1.j | son | [Yes]{.mark} / No |  |  |
| B2 | contracts/verification/ |  | [Yes]{.mark} / No |  |  |
| B3 | contracts/deployment | / | [Yes]{.mark} / No |  |  |
| B7 | admin-key-audit-v1.js | on | [Yes]{.mark} / No |  |  |

> RG-B1 - B5 risk gates - Green / BLOCK / HOLD

## Phase C - Technical attestation (no checkpoint IDs)

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Pools match manifest</strong></p>
</blockquote></th>
<th><blockquote>
<p><mark>Yes</mark> / No</p>
</blockquote></th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>bridgeActive = false</strong></p>
</blockquote></td>
<td><blockquote>
<p><mark>Yes</mark> / No</p>
</blockquote></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Observers ready</strong></p>
</blockquote></td>
<td><blockquote>
<p><mark>Yes</mark> / No</p>
</blockquote></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Attestation date</strong></p>
</blockquote></td>
<td>13 June 2026t</td>
</tr>
</tbody>
</table>

> **Phase D (quorum: Commander + Operator)**

| **Checkpoint** | **Evidence artifact** | **SHA-256** | **Reviewed** | **Sign date** | **Notes** |
|----|----|----|----|----|----|
| D3 | confirmation-policy-v1 | .json | [Yes]{.mark} / No |  |  |
| D4 | bridge-params-v1.json |  | [Yes]{.mark} / No |  |  |
| D5 | observer-attestation-v | 1.json | [Yes]{.mark} / No |  |  |
| D6 | bridges/dry-run-v1/ |  | [Yes /]{.mark} No |  |  |

> RG-D2, RG-D4, RG-D5 - Green / HOLD / BLOCK

## Phase E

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
<td>E2</td>
<td>Dashboard state attes</td>
<td><blockquote>
<p>tation</p>
</blockquote></td>
<td><mark>Yes</mark> / No</td>
<td></td>
<td>screenshot hash</td>
</tr>
<tr>
<td>E3</td>
<td>exchange-health-v1.js</td>
<td><blockquote>
<p>on</p>
</blockquote></td>
<td><mark>Yes</mark> / No</td>
<td></td>
<td>Kraken, Bybit</td>
</tr>
</tbody>
</table>

## Preflight runbook sovereign-liquidity-preflight-v1

<table style="width:90%;">
<colgroup>
<col style="width: 22%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr>
<th><blockquote>
<p><strong>Preflight PASS reviewed</strong></p>
</blockquote></th>
<th><strong>Yes</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td><blockquote>
<p><strong>Scaffold validated</strong></p>
</blockquote></td>
<td><strong>Yes</strong></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Operator signature</strong></p>
</blockquote></td>
<td><img src="media/image1.png" style="width:2.31196in;height:0.59397in" alt="A black background with a black square AI-generated content may be incorrect." /></td>
</tr>
<tr>
<td><blockquote>
<p><strong>Date UTC</strong></p>
</blockquote></td>
<td><strong>13 June 2026 18:29</strong></td>
</tr>
</tbody>
</table>

> File signed PDF to evidence/sovereign-liquidity/signatures/. Update matching JSON approval records. Do not include PII or secrets.
