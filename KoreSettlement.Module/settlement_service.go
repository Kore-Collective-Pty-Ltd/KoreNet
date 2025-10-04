package main

import (
	"context"
	"fmt"
	"log"
	"time"

	"google.golang.org/protobuf/types/known/timestamppb"
)

type SettlementServer struct {
	UnimplementedKoreSettlementServiceServer
}

func (s *SettlementServer) InitiatePayment(ctx context.Context, req *PaymentInitiationRequest) (*PaymentInitiationResponse, error) {
	log.Printf("Initiating payment: %s", req.PaymentId)

	if req.UsePopupFlow {
		return &PaymentInitiationResponse{
			Success:      true,
			PaymentId:    req.PaymentId,
			Status:       "requires_approval",
			ApprovalUrl:  fmt.Sprintf("https://api.paymentgateway.com/approve/%s", req.PaymentId),
			ExpiresAt:    timestamppb.New(time.Now().Add(30 * time.Minute)),
			ClientSecret: "seti_" + req.PaymentId + "_secret",
		}, nil
	}

	return &PaymentInitiationResponse{
		Success:   true,
		PaymentId: req.PaymentId,
		Status:    "settlement_initiated",
	}, nil
}

func (s *SettlementServer) ProcessSettlementBatch(ctx context.Context, req *SettlementBatchRequest) (*SettlementBatchResponse, error) {
	var results []*PaymentInitiationResponse
	successful := 0
	failed := 0

	for _, payment := range req.Payments {
		result, err := s.InitiatePayment(ctx, payment)
		if err != nil {
			failed++
			result = &PaymentInitiationResponse{
				Success:      false,
				ErrorMessage: err.Error(),
			}
		} else {
			successful++
		}
		results = append(results, result)
	}

	mt910 := &MT910{
		MessageId:           "MT910_" + req.BatchId,
		SettlementReference: req.SettlementReference,
		Status:              SettlementStatus_SETTLEMENT_COMPLETED,
		Timestamp:           timestamppb.Now(),
	}

	return &SettlementBatchResponse{
		Success:            successful > 0,
		BatchId:            req.BatchId,
		SuccessfulPayments: int32(successful),
		FailedPayments:     int32(failed),
		Results:            results,
		Mt910Confirmation:  mt910,
	}, nil
}
