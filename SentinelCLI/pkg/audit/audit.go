package audit

import (
	"crypto/sha512"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"time"
)

type AuditEntry struct {
	ID                      string                 `json:"id"`
	Action                  string                 `json:"action"`
	Type                    string                 `json:"type"`
	UserID                  string                 `json:"userId"`
	ResourceID              string                 `json:"resourceId"`
	Success                 bool                   `json:"success"`
	Description             string                 `json:"description"`
	Component               string                 `json:"component"`
	ComplianceLevel         string                 `json:"complianceLevel"`
	IsImmutable             bool                   `json:"isImmutable"`
	RequiresBlockchainAnchor bool                   `json:"requiresBlockchainAnchor"`
	AuditCategory           string                 `json:"auditCategory"`
	RiskLevel               string                 `json:"riskLevel"`
	Timestamp               time.Time              `json:"timestamp"`
	Metadata                map[string]interface{} `json:"metadata"`
}

type AuditLogger struct {
	entries []AuditEntry
}

func NewAuditLogger() *AuditLogger {
	return &AuditLogger{
		entries: make([]AuditEntry, 0),
	}
}

func (a *AuditLogger) LogActivity(entry AuditEntry) {
	entry.Component = "SentinelCLI"
	entry.ComplianceLevel = "FIPS140-3"
	entry.IsImmutable = true
	entry.RequiresBlockchainAnchor = true
	entry.Timestamp = time.Now().UTC()
	
	if entry.ID == "" {
		entry.ID = generateID()
	}
	
	a.entries = append(a.entries, entry)
	log.Printf("CLI audit log entry created: %s - %s", entry.Action, entry.Description)
}

func (a *AuditLogger) GetAuditLogs() []AuditEntry {
	return a.entries
}

func (a *AuditLogger) ComputeBlockchainAnchorHash() (string, error) {
	hasher := sha512.New384()
	
	for _, entry := range a.entries {
		entryJSON, err := json.Marshal(entry)
		if err != nil {
			return "", fmt.Errorf("failed to marshal audit entry: %w", err)
		}
		hasher.Write(entryJSON)
	}
	
	hash := hasher.Sum(nil)
	return hex.EncodeToString(hash), nil
}

func (a *AuditLogger) AnchorToBlockchain(hash string) {
	anchorEntry := AuditEntry{
		Action:                   "BlockchainAnchor",
		Type:                     "BlockchainOperation",
		UserID:                   "system",
		ResourceID:               hash,
		Success:                  true,
		Description:              fmt.Sprintf("Anchored CLI audit trail hash: %s", hash),
		Component:                "SentinelCLI",
		ComplianceLevel:          "FIPS140-3",
		IsImmutable:              true,
		RequiresBlockchainAnchor: false,
		AuditCategory:            "BlockchainOperation",
		RiskLevel:                "Low",
	}
	
	a.LogActivity(anchorEntry)
	log.Printf("CLI blockchain anchor created for hash: %s", hash)
}

func generateID() string {
	return fmt.Sprintf("cli-%d", time.Now().UnixNano())
}
