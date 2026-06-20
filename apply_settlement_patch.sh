#!/bin/bash

# Full Settlement Integration Patch Application

echo "Applying Kore Settlement Integration Patch..."

# 1. Create enhanced protocol files
cat > koresettlement_enhanced.proto << 'EOF'
$(jq -r '.protocol_updates.koresettlement_enhanced.proto' $0)
EOF

# 2. Generate API client code
buf generate
protoc --proto_path=. --go_out=. --go-grpc_out=. koresettlement_enhanced.proto

# 3. Create settlement service implementation
cat > settlement_service.go << 'EOF'
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"

	"github.com/kore/settlement"
	"google.golang.org/protobuf/types/known/timestamppb"
)

type SettlementServer struct {
	settlement.UnimplementedKoreSettlementServiceServer
}

func (s *SettlementServer) InitiatePayment(ctx context.Context, req *settlement.PaymentInitiationRequest) (*settlement.PaymentInitiationResponse, error) {
	log.Printf("Initiating payment: %s", req.PaymentId)

	// Simulate payment gateway integration
	if req.UsePopupFlow {
		return &settlement.PaymentInitiationResponse{
			Success:      true,
			PaymentId:    req.PaymentId,
			Status:       "requires_approval",
			ApprovalUrl:  fmt.Sprintf("https://api.paymentgateway.com/approve/%s", req.PaymentId),
			ExpiresAt:    timestamppb.New(time.Now().Add(30 * time.Minute)),
			ClientSecret: "seti_" + req.PaymentId + "_secret",
		}, nil
	}

	// Direct settlement flow
	return &settlement.PaymentInitiationResponse{
		Success:   true,
		PaymentId: req.PaymentId,
		Status:    "settlement_initiated",
	}, nil
}

func (s *SettlementServer) ProcessSettlementBatch(ctx context.Context, req *settlement.SettlementBatchRequest) (*settlement.SettlementBatchResponse, error) {
	var results []*settlement.PaymentInitiationResponse
	successful := 0
	failed := 0

	for _, payment := range req.Payments {
		result, err := s.InitiatePayment(ctx, payment)
		if err != nil {
			failed++
			result = &settlement.PaymentInitiationResponse{
				Success:      false,
				ErrorMessage: err.Error(),
			}
		} else {
			successful++
		}
		results = append(results, result)
	}

	// Generate MT910 confirmation
	mt910 := &settlement.MT910{
		MessageId:           "MT910_" + req.BatchId,
		SettlementReference: req.SettlementReference,
		Status:              settlement.SettlementStatus_SETTLEMENT_COMPLETED,
		Timestamp:           timestamppb.Now(),
	}

	return &settlement.SettlementBatchResponse{
		Success:           successful > 0,
		BatchId:           req.BatchId,
		SuccessfulPayments: int32(successful),
		FailedPayments:     int32(failed),
		Results:           results,
		Mt910Confirmation: mt910,
	}, nil
}
EOF

# 4. Create webhook handler
cat > webhook_handler.go << 'EOF'
package main

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"io"
	"net/http"

	"github.com/kore/settlement"
)

func WebhookHandler(w http.ResponseWriter, r *http.Request) {
	body, _ := io.ReadAll(r.Body)
	
	// Verify webhook signature
	signature := r.Header.Get("Webhook-Signature")
	if !verifySignature(body, signature, "your_webhook_secret") {
		w.WriteHeader(http.StatusUnauthorized)
		return
	}

	var webhook settlement.SettlementWebhook
	if err := json.Unmarshal(body, &webhook); err != nil {
		w.WriteHeader(http.StatusBadRequest)
		return
	}

	// Process webhook based on event type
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
EOF

echo "Settlement integration patch applied successfully!"
echo "Next steps:"
echo "1. Review generated protocol files"
echo "2. Implement business logic in settlement_service.go"
echo "3. Configure webhook endpoints"
echo "4. Test with settlement batch requests"
