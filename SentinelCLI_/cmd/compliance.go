package cmd

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"strings"

	"github.com/spf13/cobra"
)

var complianceCmd = &cobra.Command{
	Use:   "compliance",
	Short: "Manage compliance and audit operations",
	Long:  `Manage compliance standards including PCI-DSS, GDPR, and banking security requirements`,
}

var pciDssCmd = &cobra.Command{
	Use:   "pci-dss",
	Short: "Check PCI-DSS 4.0 compliance",
	Run: func(cmd *cobra.Command, args []string) {
		compliance, err := getPciDssCompliance()
		if err != nil {
			log.Fatalf("Error fetching PCI-DSS compliance: %v", err)
		}

		fmt.Println("PCI-DSS 4.0 Compliance Report")
		fmt.Println("=============================")
		fmt.Printf("Standard: %s\n", compliance.Standard)
		fmt.Printf("Overall Compliance: %.1f%%\n", compliance.OverallCompliance)
		fmt.Printf("Last Assessment: %s\n", compliance.LastAssessment)
		fmt.Printf("Next Assessment: %s\n", compliance.NextAssessment)
		fmt.Println()

		fmt.Println("Requirements:")
		for _, req := range compliance.Requirements {
			fmt.Printf("  %s. %s - %s (%d%%)\n", req.Number, req.Description, req.Status, req.Score)
		}
		fmt.Println()

		fmt.Println("Security Controls:")
		for key, value := range compliance.SecurityControls {
			fmt.Printf("  %s: %v\n", key, value)
		}
	},
}

var gdprCmd = &cobra.Command{
	Use:   "gdpr",
	Short: "Check GDPR compliance",
	Run: func(cmd *cobra.Command, args []string) {
		compliance, err := getGdprCompliance()
		if err != nil {
			log.Fatalf("Error fetching GDPR compliance: %v", err)
		}

		fmt.Println("GDPR Compliance Report")
		fmt.Println("======================")
		fmt.Printf("Standard: %s\n", compliance.Standard)
		fmt.Printf("Overall Compliance: %.1f%%\n", compliance.OverallCompliance)
		fmt.Printf("Last Assessment: %s\n", compliance.LastAssessment)
		fmt.Printf("Next Assessment: %s\n", compliance.NextAssessment)
		fmt.Println()

		fmt.Println("Data Subject Rights:")
		for key, value := range compliance.DataSubjectRights {
			fmt.Printf("  %s: %v\n", key, value)
		}
		fmt.Println()

		fmt.Println("Data Processing Principles:")
		for _, principle := range compliance.DataProcessingPrinciples {
			fmt.Printf("  %s - %s (%d%%)\n", principle.Principle, principle.Status, principle.Score)
		}
	},
}

var bankingCmd = &cobra.Command{
	Use:   "banking",
	Short: "Check banking security compliance",
	Run: func(cmd *cobra.Command, args []string) {
		compliance, err := getBankingCompliance()
		if err != nil {
			log.Fatalf("Error fetching banking compliance: %v", err)
		}

		fmt.Println("Banking Security Compliance Report")
		fmt.Println("==================================")
		fmt.Printf("Standards: %v\n", compliance.Standards)
		fmt.Printf("Overall Compliance: %.1f%%\n", compliance.OverallCompliance)
		fmt.Printf("Last Assessment: %s\n", compliance.LastAssessment)
		fmt.Printf("Next Assessment: %s\n", compliance.NextAssessment)
		fmt.Println()

		fmt.Println("Security Frameworks:")
		for key, framework := range compliance.SecurityFrameworks {
			fmt.Printf("  %s:\n", key)
			frameworkMap := framework.(map[string]interface{})
			for subKey, subValue := range frameworkMap {
				fmt.Printf("    %s: %v\n", subKey, subValue)
			}
		}
	},
}

var validateCmd = &cobra.Command{
	Use:   "validate [standard]",
	Short: "Validate compliance for a specific standard",
	Args:  cobra.ExactArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		standard := args[0]
		
		fmt.Printf("Starting compliance validation for: %s\n", standard)
		
		result, err := validateCompliance(standard)
		if err != nil {
			log.Fatalf("Validation failed: %v", err)
		}

		fmt.Printf("Validation completed successfully!\n")
		fmt.Printf("Results: %s\n", result)
	},
}

var auditTrailCmd = &cobra.Command{
	Use:   "audit-trail",
	Short: "View audit trail",
	Run: func(cmd *cobra.Command, args []string) {
		days, _ := cmd.Flags().GetInt("days")
		
		auditTrail, err := getAuditTrail(days)
		if err != nil {
			log.Fatalf("Error fetching audit trail: %v", err)
		}

		fmt.Printf("Audit Trail (Last %d days)\n", days)
		fmt.Println("==========================")
		fmt.Printf("Total Events: %d\n", auditTrail.TotalEvents)
		fmt.Println()

		fmt.Println("Event Categories:")
		for key, value := range auditTrail.EventCategories {
			fmt.Printf("  %s: %v\n", key, value)
		}
		fmt.Println()

		fmt.Println("Recent Events:")
		for _, event := range auditTrail.RecentEvents {
			fmt.Printf("  [%s] %s - %s by %s (%s) - %s\n", 
				event.Timestamp, event.EventType, event.Resource, event.User, event.IpAddress, event.Result)
		}
		fmt.Println()

		fmt.Println("Integrity Verification:")
		for key, value := range auditTrail.IntegrityVerification {
			fmt.Printf("  %s: %v\n", key, value)
		}
	},
}

func init() {
	rootCmd.AddCommand(complianceCmd)
	
	complianceCmd.AddCommand(pciDssCmd)
	complianceCmd.AddCommand(gdprCmd)
	complianceCmd.AddCommand(bankingCmd)
	complianceCmd.AddCommand(validateCmd)
	complianceCmd.AddCommand(auditTrailCmd)

	auditTrailCmd.Flags().IntP("days", "d", 30, "Number of days to include in audit trail")
}

type PciDssCompliance struct {
	Standard           string                 `json:"standard"`
	LastAssessment     string                 `json:"lastAssessment"`
	NextAssessment     string                 `json:"nextAssessment"`
	OverallCompliance  float64                `json:"overallCompliance"`
	Requirements       []ComplianceRequirement `json:"requirements"`
	SecurityControls   map[string]interface{} `json:"securityControls"`
}

type GdprCompliance struct {
	Standard                  string                 `json:"standard"`
	LastAssessment           string                 `json:"lastAssessment"`
	NextAssessment           string                 `json:"nextAssessment"`
	OverallCompliance        float64                `json:"overallCompliance"`
	DataSubjectRights        map[string]interface{} `json:"dataSubjectRights"`
	DataProcessingPrinciples []GdprPrinciple        `json:"dataProcessingPrinciples"`
}

type BankingCompliance struct {
	Standards            []string               `json:"standards"`
	LastAssessment       string                 `json:"lastAssessment"`
	NextAssessment       string                 `json:"nextAssessment"`
	OverallCompliance    float64                `json:"overallCompliance"`
	SecurityFrameworks   map[string]interface{} `json:"securityFrameworks"`
}

type ComplianceRequirement struct {
	Number      string `json:"number"`
	Description string `json:"description"`
	Status      string `json:"status"`
	Score       int    `json:"score"`
}

type GdprPrinciple struct {
	Principle string `json:"principle"`
	Status    string `json:"status"`
	Score     int    `json:"score"`
}

type AuditTrail struct {
	Period                 map[string]string      `json:"period"`
	TotalEvents           int                    `json:"totalEvents"`
	EventCategories       map[string]interface{} `json:"eventCategories"`
	RecentEvents          []AuditEvent           `json:"recentEvents"`
	IntegrityVerification map[string]interface{} `json:"integrityVerification"`
}

type AuditEvent struct {
	EventType string `json:"eventType"`
	User      string `json:"user"`
	Resource  string `json:"resource"`
	Result    string `json:"result"`
	IpAddress string `json:"ipAddress"`
	Timestamp string `json:"timestamp"`
}

func getPciDssCompliance() (*PciDssCompliance, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/compliance/pci-dss", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var compliance PciDssCompliance
	if err := json.NewDecoder(resp.Body).Decode(&compliance); err != nil {
		return nil, err
	}

	return &compliance, nil
}

func getGdprCompliance() (*GdprCompliance, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/compliance/gdpr", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var compliance GdprCompliance
	if err := json.NewDecoder(resp.Body).Decode(&compliance); err != nil {
		return nil, err
	}

	return &compliance, nil
}

func getBankingCompliance() (*BankingCompliance, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/compliance/banking", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var compliance BankingCompliance
	if err := json.NewDecoder(resp.Body).Decode(&compliance); err != nil {
		return nil, err
	}

	return &compliance, nil
}

func validateCompliance(standard string) (string, error) {
	apiURL := getAPIURL()
	
	payload := map[string]interface{}{
		"Standard": standard,
	}

	jsonData, err := json.Marshal(payload)
	if err != nil {
		return "", err
	}

	resp, err := http.Post(
		fmt.Sprintf("%s/api/compliance/validate", apiURL),
		"application/json",
		strings.NewReader(string(jsonData)),
	)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	var result map[string]interface{}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return "", err
	}

	resultJSON, _ := json.MarshalIndent(result, "", "  ")
	return string(resultJSON), nil
}

func getAuditTrail(days int) (*AuditTrail, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/compliance/audit-trail?days=%d", apiURL, days))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var auditTrail AuditTrail
	if err := json.NewDecoder(resp.Body).Decode(&auditTrail); err != nil {
		return nil, err
	}

	return &auditTrail, nil
}
