// Custom electron-builder Windows code-sign hook.
//
// Signs each artifact with Azure Trusted Signing via the TrustedSigning
// PowerShell module + DefaultAzureCredential (which picks up an interactive
// `az login` / workload-identity token). This deliberately avoids
// electron-builder's native `azureSignOptions`, which hard-requires a
// service-principal via Azure.Identity EnvironmentCredential
// (AZURE_TENANT_ID/CLIENT_ID/CLIENT_SECRET) and throws before signing when
// those are absent.
//
// Prereqs on the build host:
//   - `Install-Module TrustedSigning -Scope CurrentUser`
//   - `az login` as an identity holding "Artifact Signing Certificate Profile
//     Signer" on the korenet-signing account.
//
// Account:  korenet-signing (RG korenetprod, eastus)
// Endpoint: https://eus.codesigning.azure.net
// Profile:  KoreCollective (Private Trust)
'use strict';

const { execFileSync } = require('node:child_process');

exports.default = async function sign(configuration) {
  const file = configuration && configuration.path;
  if (!file) return;

  const command = [
    "$ErrorActionPreference='Stop';",
    'Invoke-TrustedSigning',
    '-Endpoint https://eus.codesigning.azure.net',
    '-CodeSigningAccountName korenet-signing',
    '-CertificateProfileName KoreCollective',
    "-Files '" + file + "'",
    '-FileDigest SHA256',
    '-TimestampRfc3161 http://timestamp.acs.microsoft.com',
    '-TimestampDigest SHA256',
  ].join(' ');

  execFileSync('pwsh', ['-NoProfile', '-Command', command], { stdio: 'inherit' });
};
