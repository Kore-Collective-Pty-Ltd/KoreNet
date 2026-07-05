#!/usr/bin/env bash
# Install or upgrade kubelogin for AKS kubectl access (device code / Azure CLI auth).
# Usage:
#   ./Scripts/install-kubelogin.sh
#   KUBELOGIN_VERSION=v0.2.18 ./Scripts/install-kubelogin.sh
#   CONVERT_KUBECONFIG=azurecli CLUSTER=akskoreneet RESOURCE_GROUP=korenetprod ./Scripts/install-kubelogin.sh
set -euo pipefail

KUBELOGIN_VERSION="${KUBELOGIN_VERSION:-}"
INSTALL_DIR="${INSTALL_DIR:-/usr/local/bin}"
CONVERT_KUBECONFIG="${CONVERT_KUBECONFIG:-}"
CLUSTER="${CLUSTER:-}"
RESOURCE_GROUP="${RESOURCE_GROUP:-korenetprod}"

log() { echo "[install-kubelogin] $*"; }

detect_arch() {
  case "$(uname -m)" in
    x86_64|amd64) echo "amd64" ;;
    aarch64|arm64) echo "arm64" ;;
    *)
      log "ERROR: unsupported architecture: $(uname -m)"
      exit 1
      ;;
  esac
}

resolve_version() {
  if [[ -n "${KUBELOGIN_VERSION}" ]]; then
    echo "${KUBELOGIN_VERSION}"
    return 0
  fi
  curl -fsSL https://api.github.com/repos/Azure/kubelogin/releases/latest \
    | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])'
}

install_kubelogin() {
  local version="$1"
  local arch="$2"
  local zip_name="kubelogin-linux-${arch}.zip"
  local tmp_dir
  tmp_dir="$(mktemp -d)"

  log "Downloading kubelogin ${version} (${arch})..."
  curl -fsSL \
    -o "${tmp_dir}/${zip_name}" \
    "https://github.com/Azure/kubelogin/releases/download/${version}/${zip_name}"

  unzip -o "${tmp_dir}/${zip_name}" -d "${tmp_dir}/extract" >/dev/null
  local binary="${tmp_dir}/extract/bin/linux_${arch}/kubelogin"
  if [[ ! -f "${binary}" ]]; then
    log "ERROR: expected binary not found in archive: ${binary}"
    exit 1
  fi

  if [[ -w "${INSTALL_DIR}" ]]; then
    install -m 0755 "${binary}" "${INSTALL_DIR}/kubelogin"
  else
    sudo install -m 0755 "${binary}" "${INSTALL_DIR}/kubelogin"
  fi

  log "Installed: $("${INSTALL_DIR}/kubelogin" --version | head -1)"
  rm -rf "${tmp_dir}"
}

maybe_convert_kubeconfig() {
  if [[ -z "${CONVERT_KUBECONFIG}" ]]; then
    return 0
  fi
  if ! command -v az >/dev/null 2>&1; then
    log "WARN: az not found; skipping kubeconfig conversion"
    return 0
  fi
  if [[ -n "${CLUSTER}" ]]; then
    log "Fetching AKS credentials for ${CLUSTER} (${RESOURCE_GROUP})..."
    az aks get-credentials -g "${RESOURCE_GROUP}" -n "${CLUSTER}" --overwrite-existing
  fi
  log "Converting kubeconfig to login mode: ${CONVERT_KUBECONFIG}"
  kubelogin convert-kubeconfig -l "${CONVERT_KUBECONFIG}"
}

main() {
  local arch version
  arch="$(detect_arch)"
  version="$(resolve_version)"
  install_kubelogin "${version}" "${arch}"
  maybe_convert_kubeconfig
  log "Done."
}

main "$@"
