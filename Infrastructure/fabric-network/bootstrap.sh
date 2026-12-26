#!/bin/sh
# Full fabric-net bootstrap: channel + chaincode lifecycle. Idempotent-ish; safe to re-run.
set -x
cd /shared || exit 1

ORDERER_CA=/shared/crypto-config/ordererOrganizations/example.com/orderers/orderer.example.com/tls/ca.crt
PEER_TLS_CA=/shared/crypto-config/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt

# --- 1. orderer joins omegachannel (channel participation API) ---
osnadmin channel list -o localhost:9443 2>&1 | grep -q omegachannel || \
  osnadmin channel join --channelID omegachannel --config-block /shared/genesis.block -o localhost:9443
sleep 2
osnadmin channel list -o localhost:9443

# --- 2. peer joins omegachannel ---
peer channel list 2>&1 | grep -q omegachannel || peer channel join -b /shared/genesis.block
peer channel list

# --- 3. chaincode source ---
mkdir -p /shared/ccsrc /shared/cc
cat > /shared/ccsrc/main.go <<'GO_EOF'
package main

import (
	"fmt"
	"os"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	pb "github.com/hyperledger/fabric-protos-go/peer"
)

type KV struct{}

func (t *KV) Init(stub shim.ChaincodeStubInterface) pb.Response {
	return shim.Success(nil)
}

func (t *KV) Invoke(stub shim.ChaincodeStubInterface) pb.Response {
	fn, args := stub.GetFunctionAndParameters()
	switch fn {
	case "put":
		if len(args) != 2 {
			return shim.Error("put requires key and value")
		}
		if err := stub.PutState(args[0], []byte(args[1])); err != nil {
			return shim.Error(err.Error())
		}
		return shim.Success(nil)
	case "get":
		if len(args) != 1 {
			return shim.Error("get requires key")
		}
		v, err := stub.GetState(args[0])
		if err != nil {
			return shim.Error(err.Error())
		}
		if v == nil {
			return shim.Error("key not found")
		}
		return shim.Success(v)
	}
	return shim.Error("unknown function: " + fn)
}

func main() {
	server := &shim.ChaincodeServer{
		CCID:     os.Getenv("CHAINCODE_CCID"),
		Address:  os.Getenv("CHAINCODE_SERVER_ADDRESS"),
		CC:       new(KV),
		TLSProps: shim.TLSProperties{Disabled: true},
	}
	fmt.Printf("kvserver starting ccid=%s addr=%s\n", os.Getenv("CHAINCODE_CCID"), os.Getenv("CHAINCODE_SERVER_ADDRESS"))
	if err := server.Start(); err != nil {
		fmt.Printf("kvserver fatal: %v\n", err)
		os.Exit(1)
	}
}
GO_EOF

# --- 4. build chaincode binary ---
if ! command -v go >/dev/null 2>&1; then
  if [ ! -x /shared/go/bin/go ]; then
    echo "installing go..."
    curl -sSL -o /shared/go.tgz https://go.dev/dl/go1.22.5.linux-amd64.tar.gz && \
      tar -C /shared -xzf /shared/go.tgz
  fi
  export PATH=/shared/go/bin:$PATH
fi
go version
cd /shared/ccsrc
[ -f go.mod ] || go mod init kv
go mod tidy
go build -o /shared/cc/kvserver . && echo "kvserver built"
cd /shared

# --- 5. ccaas package ---
rm -rf /shared/pkg && mkdir -p /shared/pkg && cd /shared/pkg
cat > connection.json <<'EOF'
{"address":"127.0.0.1:9999","dial_timeout":"10s","tls_required":false}
EOF
tar cfz code.tar.gz connection.json
cat > metadata.json <<'EOF'
{"type":"ccaas","label":"kv_1"}
EOF
tar cfz /shared/kv_ccaas.tar.gz metadata.json code.tar.gz
cd /shared

# --- 6. install ---
peer lifecycle chaincode install /shared/kv_ccaas.tar.gz
PKGID=$(peer lifecycle chaincode queryinstalled 2>/dev/null | awk -F'Package ID: ' '/Package ID: kv_1/{print $2}' | awk -F',' '{print $1}' | head -1 | tr -d ' ')
echo "PKGID=[$PKGID]"
echo "$PKGID" > /shared/pkgid.txt

# --- 7. (re)start chaincode server with correct CCID ---
pkill kvserver 2>/dev/null; sleep 1
CHAINCODE_CCID="$PKGID" CHAINCODE_SERVER_ADDRESS=0.0.0.0:9999 nohup /shared/cc/kvserver >/shared/cc/kvserver.log 2>&1 &
sleep 2
cat /shared/cc/kvserver.log

# --- 8. approve + commit ---
peer lifecycle chaincode approveformyorg -o orderer.example.com:7050 --tls --cafile "$ORDERER_CA" \
  --channelID omegachannel --name kv --version 1 --package-id "$PKGID" --sequence 1
peer lifecycle chaincode commit -o orderer.example.com:7050 --tls --cafile "$ORDERER_CA" \
  --channelID omegachannel --name kv --version 1 --sequence 1 \
  --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles "$PEER_TLS_CA"
peer lifecycle chaincode querycommitted -C omegachannel

echo "BOOTSTRAP_DONE"
