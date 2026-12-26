#!/bin/sh
# docanchor chaincode: KoreNet document anchoring on Fabric — mirrors the
# KoreChain DocumentSetAnchored semantics so Fabric can serve as an anchor rail.
set -x
cd /shared || exit 1

ORDERER_CA=/shared/crypto-config/ordererOrganizations/example.com/orderers/orderer.example.com/tls/ca.crt
PEER_TLS_CA=/shared/crypto-config/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt
export PATH=/shared/go/bin:$PATH

# --- source ---
mkdir -p /shared/anchorsrc
cat > /shared/anchorsrc/main.go <<'GO_EOF'
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	pb "github.com/hyperledger/fabric-protos-go/peer"
)

// AnchorRecord is the immutable anchoring evidence for one document.
type AnchorRecord struct {
	DocID    string `json:"docId"`
	SHA256   string `json:"sha256"`
	Emitter  string `json:"emitter"`
	TxID     string `json:"txId"`
	UnixTime int64  `json:"unixTime"`
}

type DocAnchor struct{}

func (t *DocAnchor) Init(stub shim.ChaincodeStubInterface) pb.Response {
	return shim.Success(nil)
}

func (t *DocAnchor) Invoke(stub shim.ChaincodeStubInterface) pb.Response {
	fn, args := stub.GetFunctionAndParameters()
	switch fn {
	case "anchor":
		return t.anchor(stub, args)
	case "verify":
		return t.verify(stub, args)
	}
	return shim.Error("unknown function: " + fn)
}

// anchor(docId, sha256hex, emitter) — immutable, idempotent-failing.
func (t *DocAnchor) anchor(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 3 {
		return shim.Error("anchor requires docId, sha256hex, emitter")
	}
	key := "ANCHOR_" + args[0]
	existing, err := stub.GetState(key)
	if err != nil {
		return shim.Error(err.Error())
	}
	if existing != nil {
		return shim.Error("document already anchored: " + args[0])
	}
	ts, err := stub.GetTxTimestamp()
	if err != nil {
		return shim.Error(err.Error())
	}
	rec := AnchorRecord{
		DocID:    args[0],
		SHA256:   args[1],
		Emitter:  args[2],
		TxID:     stub.GetTxID(),
		UnixTime: ts.GetSeconds(),
	}
	buf, err := json.Marshal(rec)
	if err != nil {
		return shim.Error(err.Error())
	}
	if err := stub.PutState(key, buf); err != nil {
		return shim.Error(err.Error())
	}
	if err := stub.SetEvent("DocumentSetAnchored", buf); err != nil {
		return shim.Error(err.Error())
	}
	return shim.Success(buf)
}

// verify(docId) → the anchor record, or error when absent.
func (t *DocAnchor) verify(stub shim.ChaincodeStubInterface, args []string) pb.Response {
	if len(args) != 1 {
		return shim.Error("verify requires docId")
	}
	buf, err := stub.GetState("ANCHOR_" + args[0])
	if err != nil {
		return shim.Error(err.Error())
	}
	if buf == nil {
		return shim.Error("no anchor for document: " + args[0])
	}
	return shim.Success(buf)
}

func main() {
	server := &shim.ChaincodeServer{
		CCID:     os.Getenv("CHAINCODE_CCID"),
		Address:  os.Getenv("CHAINCODE_SERVER_ADDRESS"),
		CC:       new(DocAnchor),
		TLSProps: shim.TLSProperties{Disabled: true},
	}
	fmt.Printf("docanchor starting ccid=%s addr=%s\n", os.Getenv("CHAINCODE_CCID"), os.Getenv("CHAINCODE_SERVER_ADDRESS"))
	if err := server.Start(); err != nil {
		fmt.Printf("docanchor fatal: %v\n", err)
		os.Exit(1)
	}
}
GO_EOF

# --- build ---
cd /shared/anchorsrc
cp /shared/ccsrc/go.mod go.mod 2>/dev/null || go mod init docanchor
go mod tidy
go build -o /shared/cc/docanchor . && echo "docanchor built"
cd /shared

# --- package ccaas on port 9998 ---
rm -rf /shared/pkganchor && mkdir -p /shared/pkganchor && cd /shared/pkganchor
cat > connection.json <<'EOF'
{"address":"127.0.0.1:9998","dial_timeout":"10s","tls_required":false}
EOF
tar cfz code.tar.gz connection.json
cat > metadata.json <<'EOF'
{"type":"ccaas","label":"docanchor_1"}
EOF
tar cfz /shared/docanchor_ccaas.tar.gz metadata.json code.tar.gz
cd /shared

# --- install ---
peer lifecycle chaincode install /shared/docanchor_ccaas.tar.gz 2>&1 | tail -2
PKGID=$(peer lifecycle chaincode queryinstalled 2>/dev/null | awk -F'Package ID: ' '/Package ID: docanchor_1/{print $2}' | awk -F',' '{print $1}' | head -1 | tr -d ' ')
echo "ANCHOR_PKGID=[$PKGID]"
echo "$PKGID" > /shared/anchor-pkgid.txt

# --- start server ---
pkill docanchor 2>/dev/null; sleep 1
CHAINCODE_CCID="$PKGID" CHAINCODE_SERVER_ADDRESS=0.0.0.0:9998 nohup /shared/cc/docanchor >/shared/cc/docanchor.log 2>&1 &
sleep 2
cat /shared/cc/docanchor.log

# --- approve + commit ---
peer lifecycle chaincode approveformyorg -o orderer.example.com:7050 --tls --cafile "$ORDERER_CA" \
  --channelID omegachannel --name docanchor --version 1 --package-id "$PKGID" --sequence 1
peer lifecycle chaincode commit -o orderer.example.com:7050 --tls --cafile "$ORDERER_CA" \
  --channelID omegachannel --name docanchor --version 1 --sequence 1 \
  --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles "$PEER_TLS_CA"
peer lifecycle chaincode querycommitted -C omegachannel -n docanchor

echo "ANCHOR_INSTALL_DONE"
