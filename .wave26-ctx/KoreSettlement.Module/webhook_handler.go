package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"net/http"
	"os"
)

func WebhookHandler(w http.ResponseWriter, r *http.Request) {
	body, _ := io.ReadAll(r.Body)

	secret := os.Getenv("KORE_SETTLEMENT_WEBHOOK_SECRET")
	if secret == "" {
		w.WriteHeader(http.StatusInternalServerError)
		return
	}

	signature := r.Header.Get("Webhook-Signature")
	if !verifySignature(body, signature, secret) {
		w.WriteHeader(http.StatusUnauthorized)
		return
	}

	var webhook SettlementWebhook
	if err := json.Unmarshal(body, &webhook); err != nil {
		w.WriteHeader(http.StatusBadRequest)
		return
	}

	switch webhook.EventType {
	case "payment.settlement_completed":
		handleSettlementCompleted(webhook)
	case "payment.settlement_failed":
		handleSettlementFailed(webhook)
	}

	w.WriteHeader(http.StatusOK)
}

func verifySignature(payload []byte, signature, secret string) bool {
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write(payload)
	expectedSignature := hex.EncodeToString(mac.Sum(nil))
	return hmac.Equal([]byte(signature), []byte(expectedSignature))
}

func handleSettlementCompleted(webhook SettlementWebhook) {
}

func handleSettlementFailed(webhook SettlementWebhook) {
}
