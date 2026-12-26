#!/bin/sh
# Fabric REST gateway: exposes docanchor over HTTP using the peer gateway API.
# POST /anchor {"docId","sha256","emitter"} -> submit; GET /verify/{docId} -> evaluate.
set -x
cd /shared || exit 1
export PATH=/shared/go/bin:$PATH
command -v go >/dev/null 2>&1 || export PATH=/shared/go/bin:$PATH

mkdir -p /shared/gwsrc && cd /shared/gwsrc
cat > main.go <<'GO_EOF'
package main

import (
	"crypto/x509"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"io"
	"net/http"
	"os"

	"github.com/hyperledger/fabric-gateway/pkg/client"
	"github.com/hyperledger/fabric-gateway/pkg/identity"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
)

func loadCert(path string) *x509.Certificate {
	pemBytes, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	block, _ := pem.Decode(pemBytes)
	cert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		panic(err)
	}
	return cert
}

func main() {
	tlsCert := loadCert("/shared/crypto-config/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt")
	certPool := x509.NewCertPool()
	certPool.AddCert(tlsCert)
	creds := credentials.NewClientTLSFromCert(certPool, "peer0.org1.example.com")
	conn, err := grpc.Dial("peer0.org1.example.com:7051", grpc.WithTransportCredentials(creds))
	if err != nil {
		panic(err)
	}

	idCert := loadCert("/shared/crypto-config/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp/signcerts/Admin@org1.example.com-cert.pem")
	id, err := identity.NewX509Identity("Org1MSP", idCert)
	if err != nil {
		panic(err)
	}
	keyBytes, err := os.ReadFile("/shared/gwkey.pem")
	if err != nil {
		panic(err)
	}
	block, _ := pem.Decode(keyBytes)
	key, err := x509.ParsePKCS8PrivateKey(block.Bytes)
	if err != nil {
		panic(fmt.Sprintf("key parse: %v", err))
	}
	sign, err := identity.NewPrivateKeySign(key)
	if err != nil {
		panic(err)
	}

	gw, err := client.Connect(id, client.WithSign(sign), client.WithClientConnection(conn))
	if err != nil {
		panic(err)
	}
	network := gw.GetNetwork("omegachannel")
	contract := network.GetContract("docanchor")

	http.HandleFunc("/anchor", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "POST only", 405)
			return
		}
		body, _ := io.ReadAll(r.Body)
		var in struct {
			DocID   string `json:"docId"`
			SHA256  string `json:"sha256"`
			Emitter string `json:"emitter"`
		}
		if err := json.Unmarshal(body, &in); err != nil || in.DocID == "" || in.SHA256 == "" {
			http.Error(w, "bad request", 400)
			return
		}
		res, commit, err := contract.SubmitAsync("anchor", client.WithArguments(in.DocID, in.SHA256, in.Emitter))
		if err != nil {
			w.WriteHeader(409)
			fmt.Fprintf(w, `{"error":%q}`, err.Error())
			return
		}
		status, err := commit.Status()
		if err != nil || !status.Successful {
			w.WriteHeader(502)
			fmt.Fprintf(w, `{"error":"commit not successful"}`)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		// merge chaincode record with commit status for a complete receipt
		var rec map[string]interface{}
		json.Unmarshal(res, &rec)
		if rec == nil {
			rec = map[string]interface{}{}
		}
		rec["blockNumber"] = status.BlockNumber
		// txId already present in the chaincode record
		out, _ := json.Marshal(rec)
		w.Write(out)
	})

	http.HandleFunc("/verify/", func(w http.ResponseWriter, r *http.Request) {
		docID := r.URL.Path[len("/verify/"):]
		res, err := contract.EvaluateTransaction("verify", docID)
		if err != nil {
			w.WriteHeader(404)
			fmt.Fprintf(w, `{"error":%q}`, err.Error())
			return
		}
		w.Header().Set("Content-Type", "application/json")
		w.Write(res)
	})

	http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"status":"up"}`))
	})

	fmt.Println("fabric-gateway REST listening on :8085")
	if err := http.ListenAndServe("0.0.0.0:8085", nil); err != nil {
		panic(err)
	}
}
GO_EOF

# extract admin private key in PKCS8 pem for the signer
KEYSTORE=/shared/crypto-config/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp/keystore
KEYFILE=$(ls $KEYSTORE/*_sk 2>/dev/null | head -1)
cp "$KEYFILE" /shared/gwkey.pem && echo "key copied"

go mod init gw 2>/dev/null || true
go mod tidy
go build -o /shared/cc/fabgw . && echo "fabgw built"

pkill fabgw 2>/dev/null; sleep 1
nohup /shared/cc/fabgw >/shared/cc/fabgw.log 2>&1 &
sleep 3
cat /shared/cc/fabgw.log | head -3
echo "GATEWAY_INSTALL_DONE"
