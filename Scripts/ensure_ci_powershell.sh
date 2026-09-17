#!/usr/bin/env bash
set -euo pipefail

if command -v pwsh >/dev/null 2>&1; then
  pwsh -NoLogo -NoProfile -NonInteractive -Command 'if ($PSVersionTable.PSVersion -lt [version]"7.2") { exit 1 }; $PSVersionTable.PSVersion.ToString()'
  exit 0
fi

if [[ "$(uname -s)" != "Linux" || "$(uname -m)" != "x86_64" ]]; then
  echo 'PowerShell bootstrap requires Linux x86_64 or an existing PowerShell 7.2+ installation.' >&2
  exit 1
fi

: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
: "${GITHUB_PATH:?GITHUB_PATH is required}"
version=7.4.13
checksum=59e5df675dacbfe45374c32c1bf2480168a33243423c9b19252d0476fd1b748c
umask 077
staging="$(mktemp -d "${RUNNER_TEMP}/powershell.XXXXXX")"
trap 'rm -rf -- "$staging"' EXIT
archive="${staging}/powershell.tar.gz"
curl --fail --location --retry 3 --connect-timeout 20 --max-time 300 \
  "https://github.com/PowerShell/PowerShell/releases/download/v${version}/powershell-${version}-linux-x64.tar.gz" \
  --output "$archive"
printf '%s  %s\n' "$checksum" "$archive" | sha256sum --check --status
mkdir "${staging}/runtime"
tar --extract --gzip --file "$archive" --directory "${staging}/runtime" --no-same-owner
chmod u+x "${staging}/runtime/pwsh"
"${staging}/runtime/pwsh" -NoLogo -NoProfile -NonInteractive -Command \
  'if ($PSVersionTable.PSVersion.ToString() -ne "7.4.13") { exit 1 }; $PSVersionTable.PSVersion.ToString()'
printf '%s\n' "${staging}/runtime" >> "$GITHUB_PATH"
rm -- "$archive"
trap - EXIT
