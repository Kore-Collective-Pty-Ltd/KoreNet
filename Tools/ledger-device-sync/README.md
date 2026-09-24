# KoreNet Ledger Device Sync

Cross-platform terminal utility and native Windows GUI for importing
vendor-attested ledger observations into KoreNet's authenticated Fabric Ledger
API. Every write is forced to `SHADOW`; the utility cannot sign, approve,
submit, settle, or move funds. It never asks for or stores a seed phrase, PIN,
private key, device secret, or bearer token.

## Required device adapter

The issuing authority or device vendor must provide the real hardware driver,
protocol library, attestation trust roots, and supported firmware list. This
utility invokes that verified adapter directly without a shell:

```text
<adapter> export --format korenet-ledger-device/v1 [--cursor <cursor>]
```

The adapter must verify the connected physical device and return nonzero on any
attestation, firmware, transport, or integrity failure. On success it emits one
JSON object to stdout with this contract:

```json
{
  "schemaVersion": "korenet-ledger-device/v1",
  "device": {
    "deviceId": "authority-issued-id",
    "manufacturer": "vendor name",
    "model": "device model",
    "firmwareVersion": "verified version"
  },
  "attestation": {
    "verified": true,
    "verifier": "vendor SDK and version",
    "algorithm": "vendor algorithm",
    "keyId": "non-secret verification key identifier",
    "evidenceHash": "64-character SHA-256 hex"
  },
  "entries": [{
    "entryId": "DEVICE-ENTRY-001",
    "entryType": "DEVICE_OBSERVATION",
    "accountId": "ACCOUNT-001",
    "amount": "123.4500",
    "currency": "USD",
    "debitAccount": "ACCOUNT-001",
    "creditAccount": "EXTERNAL-001",
    "reference": "REFERENCE-001",
    "description": "optional",
    "createdAt": "2026-08-25T10:00:00Z",
    "contentHash": "SHA-256 over compact key-sorted entry JSON"
  }],
  "nextCursor": "opaque-vendor-cursor"
}
```

The hash covers every entry field except `contentHash`. Amount is a JSON string
in the adapter contract to preserve its exact decimal representation. The sync
client validates the hash and submits that amount to KoreNet without rounding.

## Ledger manufacturer adapter

The bundled adapter uses Ledger's official Node USB/HID transport and Bitcoin
application packages. Ethereum address derivation uses Ledger's documented
read-only APDU over the official transport, avoiding transaction-signing APIs
and an obsolete transitive dependency tree. Install once:

```powershell
Tools\ledger-device-sync\adapters\ledger\install.ps1
```

On Linux run `Tools/ledger-device-sync/adapters/ledger/install.sh`. Both
installers use the committed lockfile, execute adapter tests, and fail if npm
reports any vulnerability.

Copy either `config.ethereum.example.json` or
`config.bitcoin.example.json`, set a local device ID, and retain
`requireAuthorization: true`. The same device ID must appear in the external
authentication policy. Ethereum history uses an Etherscan-compatible V2 API;
Bitcoin history uses an Esplora API. API credentials are read from environment
variables only.

Ledger hardware does not contain transaction history. It holds keys and derives
addresses, so the adapter obtains the address from the connected device and
then retrieves that address's confirmed public-chain history from the configured
HTTPS indexer. It never requests a seed phrase and has no signing operation.

Before starting a cycle:

1. Connect the Ledger by USB and unlock it by entering the PIN on the device.
2. Open the Ethereum or Bitcoin app matching the selected profile.
3. Complete the configured external authentication quorum.
4. The adapter derives the address, fetches history, validates exact values,
   and emits shadow entries to the sync bridge.

External authentication cannot and does not bypass the Ledger PIN or physical
device controls. The evidence hash proves the observed app/address/public-key
material for this read-only cycle; it is not a claim of government ownership or
a substitute for Ledger's supply-chain/genuine-device checks.

## Provision multiple devices and adapters

Provisioning creates an owner-only local registry and immutable snapshots of
each device's adapter profile and authentication policy. It records SHA-256
digests for the manifest, adapter artifact, profile, and policy. Every selection
and sync revalidates those hashes and fails closed on drift.

Discover installed adapters:

```powershell
korenet-ledger-provision adapters
```

Provision a Ledger device after copying and editing one account profile and the
authentication policy so all three files use the same device ID:

```powershell
korenet-ledger-provision provision `
  --device-id ledger-primary `
  --name "Primary Ledger Nano" `
  --manifest Tools\ledger-device-sync\adapters\ledger\ledger.adapter.json `
  --profile C:\KoreNet\ledger-primary.ethereum.json `
  --auth-policy C:\KoreNet\ledger-primary.auth.json `
  --token-env KORENET_LEDGER_ACCESS_TOKEN
```

Provision additional devices with different IDs, profiles, policies, or adapter
manifests. Manage them with:

```powershell
korenet-ledger-provision list
korenet-ledger-provision show --device-id ledger-primary
korenet-ledger-provision remove --device-id ledger-primary
```

Run a registered device without passing mutable adapter/profile paths:

```powershell
korenet-ledger-sync `
  --endpoint https://fabric-ledger.korenet.cloud `
  --provisioned-device ledger-primary `
  --poll-seconds 30
```

The native Windows GUI exposes the same operations under **Devices**:
**Provision device**, **Select provisioned device**, **Clear provisioned
selection**, and **Remove provisioned device**.

Additional manufacturers are onboarded by shipping an executable adapter that
emits `korenet-ledger-device/v1` plus a manifest conforming to
`adapter-manifest.schema.json`. The manifest pins the adapter artifact hash and
defines a non-shell argv template using only `{artifact}` and `{profile}`.
`korenet-ledger-provision adapters --catalog-dir <directory>` validates and
lists external catalogs before provisioning.

## Bridge mode

Bridge mode requires a configurable quorum of independent external
authentication sources before every device verify or sync cycle. Copy
`auth-policy.example.json`, set the authority-issued device ID, and replace the
example gateway URLs and trust files. Provider commands are argv arrays and are
never executed through a shell.

The included `korenet-ledger-http-auth` provider connects to real HTTPS identity
gateways with pinned CA validation. It supports mTLS client certificate/key
pairs and bearer credentials sourced only from named environment variables.
Each provider receives a fresh UUID challenge, device ID, audience, and desired
response format. Its gateway must authenticate the user/device against its real
source and return:

```json
{
  "schemaVersion": "korenet-ledger-auth-assertion/v1",
  "providerId": "government-piv",
  "subject": "authority-subject-id",
  "deviceId": "authority-issued-id",
  "audience": "korenet-ledger-bridge",
  "challenge": "the-received-uuid",
  "assuranceLevel": "hardware-backed",
  "issuedAt": "2026-08-25T10:00:00Z",
  "expiresAt": "2026-08-25T10:01:00Z",
  "proof": {
    "type": "gateway-verified-piv",
    "reference": "non-secret-audit-reference"
  }
}
```

The bridge validates provider uniqueness, device/audience/challenge binding,
time zone, freshness, expiry, maximum lifetime, and threshold. It writes the
resulting authorization bundle to a mode-0600 temporary file, passes that file
to the vendor adapter as `--authorization-file`, and deletes it immediately.
The vendor adapter must independently validate the bundle before unlocking the
hardware. A failed quorum prevents the device adapter from running.

## Linux and terminal

Python 3.11 or newer is required. No third-party Python package is needed.

```bash
chmod +x Tools/ledger-device-sync/ledger-sync.sh
export KORENET_LEDGER_ACCESS_TOKEN='<Entra access token>'
Tools/ledger-device-sync/ledger-sync.sh \
  --endpoint https://fabric-ledger.korenet.cloud \
  --adapter-command '/opt/vendor/bin/ledger-adapter' \
  --auth-policy /etc/korenet/ledger-auth-policy.json \
  --state-file "$HOME/.local/state/korenet/ledger-device.cursor" \
  --poll-seconds 30
```

On Windows Terminal or PowerShell, use `ledger-sync.ps1` with the same options.
Omit `--poll-seconds` to perform one cycle.

## Windows GUI

Set `KORENET_LEDGER_ACCESS_TOKEN` in the environment and launch:

```powershell
Tools\ledger-device-sync\ledger-sync-gui.cmd
```

The GUI stores only endpoint, adapter path, policy path, token
environment-variable name, cursor path, and polling interval under
`%LOCALAPPDATA%\KoreNet`. It never saves
the token itself. **Verify device** performs attestation without uploading
entries. **Sync once** uploads one batch. **Start live sync** polls until stopped
or until any adapter, attestation, integrity, HTTPS, or KoreNet error fails the
session closed. Enable **Bridge mode** to make the configured authentication
quorum mandatory.

For Ledger hardware, leave **Use bundled Ledger manufacturer USB/HID adapter**
enabled and select the copied Ethereum or Bitcoin account profile. The GUI
constructs the Node adapter command and passes the short-lived quorum bundle
automatically.

## Test

```powershell
python -m unittest Tools/ledger-device-sync/test_ledger_device_sync.py -v
```

Do not connect unknown hardware to a production workstation or install an
unverified driver. Direct USB/HID support cannot be implemented safely from a
device description alone; the issuing authority's protocol and trust material
are required.