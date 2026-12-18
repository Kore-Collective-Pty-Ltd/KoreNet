#!/bin/sh
# Mine KoreBTC signet blocks. The federation private keys are imported into a
# descriptor wallet on the node so it can satisfy the signet challenge; without
# them bitcoind builds a block template and silently discards it.
set -eu

: "${RPC_HOST:?RPC_HOST must be set}"
: "${RPC_PORT:=38332}"
: "${RPC_USER:?RPC_USER must be set}"
: "${RPC_PASSWORD:?RPC_PASSWORD must be set}"
: "${MINE_DESCRIPTOR:?MINE_DESCRIPTOR must be set}"
: "${WALLET_NAME:=kore-mining-v2}"
: "${NBITS:=1e0377ae}"
: "${BLOCKS:=10}"

CLI="bitcoin-cli -signet -rpcconnect=${RPC_HOST} -rpcport=${RPC_PORT} -rpcuser=${RPC_USER} -rpcpassword=${RPC_PASSWORD}"
WCLI="${CLI} -rpcwallet=${WALLET_NAME}"

echo "[miner] node height before: $(${CLI} getblockcount)"

# The wallet is created with load_on_startup, so it may already be loaded.
if ${CLI} listwallets | grep -q "\"${WALLET_NAME}\""; then
  echo "[miner] wallet ${WALLET_NAME} already loaded"
elif ${CLI} loadwallet "${WALLET_NAME}" >/dev/null 2>&1; then
  echo "[miner] loaded existing wallet ${WALLET_NAME}"
else
  echo "[miner] creating descriptor wallet ${WALLET_NAME}"
  ${CLI} createwallet "${WALLET_NAME}" false true "" false true true >/dev/null
fi

# getdescriptorinfo returns the PUBLIC form, so take only its checksum and append
# it to the original private descriptor.
CHECKSUM=$(${CLI} getdescriptorinfo "${MINE_DESCRIPTOR}" | sed -n 's/.*"checksum": "\([^"]*\)".*/\1/p')
if [ -z "${CHECKSUM}" ]; then
  echo "[miner] FAIL-GATE: could not compute descriptor checksum" >&2
  exit 1
fi
DESC_WITH_SUM="${MINE_DESCRIPTOR}#${CHECKSUM}"
PUB_DESC=$(${CLI} getdescriptorinfo "${MINE_DESCRIPTOR}" | sed -n 's/.*"descriptor": "\([^"]*\)".*/\1/p')

echo "[miner] importing federation descriptor (checksum ${CHECKSUM})"
IMPORT_RESULT=$(${WCLI} importdescriptors "[{\"desc\":\"${DESC_WITH_SUM}\",\"timestamp\":\"now\",\"active\":false,\"internal\":false}]")
echo "${IMPORT_RESULT}"
case "${IMPORT_RESULT}" in
  *'"success": true'*) : ;;
  *) echo "[miner] FAIL-GATE: descriptor import failed" >&2; exit 1 ;;
esac

# Payout address is the federation P2WSH itself, derived from the public form.
ADDR=$(${CLI} deriveaddresses "${PUB_DESC}" | sed -n 's/.*"\(tb1[^"]*\)".*/\1/p' | head -1)
: "${ADDR:?FAIL-GATE: no mining address}"
echo "[miner] mining to ${ADDR}"

signet-miner \
  --cli="${WCLI}" \
  generate \
  --address "${ADDR}" \
  --grind-cmd="bitcoin-util grind" \
  --nbits="${NBITS}" \
  --max-blocks="${BLOCKS}"

echo "[miner] node height after: $(${CLI} getblockcount)"
echo "[miner] balances:"
${WCLI} getbalances
