package main

import "google.golang.org/protobuf/types/known/timestamppb"

// UnimplementedKoreSettlementServiceServer is a local compatibility stub used
// when generated protobuf service bindings are not present in this module.
type UnimplementedKoreSettlementServiceServer struct{}

type PaymentInitiationRequest struct {
	PaymentId    string
	UsePopupFlow bool
}

type PaymentInitiationResponse struct {
	Success      bool
	PaymentId    string
	Status       string
	ApprovalUrl  string
	ExpiresAt    *timestamppb.Timestamp
	ClientSecret string
	ErrorMessage string
}

type SettlementBatchRequest struct {
	BatchId             string
	SettlementReference string
	Payments            []*PaymentInitiationRequest
}

type SettlementBatchResponse struct {
	Success            bool
	BatchId            string
	SuccessfulPayments int32
	FailedPayments     int32
	Results            []*PaymentInitiationResponse
	Mt910Confirmation  *MT910
}

type SettlementStatus int32

const (
	SettlementStatus_SETTLEMENT_UNKNOWN   SettlementStatus = 0
	SettlementStatus_SETTLEMENT_COMPLETED SettlementStatus = 1
	SettlementStatus_SETTLEMENT_FAILED    SettlementStatus = 2
)

type MT910 struct {
	MessageId           string
	SettlementReference string
	Status              SettlementStatus
	Timestamp           *timestamppb.Timestamp
}

type SettlementWebhook struct {
	EventType     string `json:"event_type"`
	PaymentId     string `json:"payment_id,omitempty"`
	SettlementRef string `json:"settlement_reference,omitempty"`
	Status        string `json:"status,omitempty"`
}
