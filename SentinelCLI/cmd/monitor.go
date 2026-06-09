package cmd

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"time"

	"github.com/spf13/cobra"
)

var monitorCmd = &cobra.Command{
	Use:   "monitor",
	Short: "Monitor system health and metrics",
	Long:  `Monitor system health, anomalies, alerts, and performance metrics`,
}

var healthCmd = &cobra.Command{
	Use:   "health",
	Short: "Check system health",
	Run: func(cmd *cobra.Command, args []string) {
		health, err := getSystemHealth()
		if err != nil {
			log.Fatalf("Error fetching system health: %v", err)
		}

		fmt.Println("System Health Status")
		fmt.Println("===================")
		fmt.Printf("Status: %s\n", health.Status)
		fmt.Printf("Timestamp: %s\n", health.Timestamp)
		fmt.Printf("Version: %s\n", health.Version)
		fmt.Printf("Environment: %s\n", health.Environment)
		fmt.Printf("Uptime: %s\n", health.Uptime)

		fmt.Println("\nSystem Metrics:")
		for key, value := range health.SystemMetrics {
			fmt.Printf("  %s: %v\n", key, value)
		}

		fmt.Println("\nComponent Status:")
		for key, value := range health.ComponentStatus {
			fmt.Printf("  %s: %v\n", key, value)
		}
	},
}

var anomaliesCmd = &cobra.Command{
	Use:   "anomalies",
	Short: "List recent anomalies",
	Run: func(cmd *cobra.Command, args []string) {
		hours, _ := cmd.Flags().GetInt("hours")

		anomalies, err := getAnomalies(hours)
		if err != nil {
			log.Fatalf("Error fetching anomalies: %v", err)
		}

		fmt.Printf("Anomalies (Last %d hours)\n", hours)
		fmt.Println("========================")
		fmt.Printf("Total Anomalies: %d\n", anomalies.TotalAnomalies)
		fmt.Printf("Critical: %d | High: %d | Medium: %d\n",
			anomalies.CriticalAnomalies,
			anomalies.HighSeverityAnomalies,
			anomalies.MediumSeverityAnomalies)

		fmt.Println("\nRecent Anomalies:")
		for _, anomaly := range anomalies.Anomalies {
			fmt.Printf("  [%s] %s - %s (Severity: %.2f)\n",
				anomaly.DetectedAt, anomaly.Type, anomaly.Description, anomaly.Severity)
		}
	},
}

var alertsCmd = &cobra.Command{
	Use:   "alerts",
	Short: "List active alerts",
	Run: func(cmd *cobra.Command, args []string) {
		alerts, err := getActiveAlerts()
		if err != nil {
			log.Fatalf("Error fetching alerts: %v", err)
		}

		fmt.Println("Active Alerts")
		fmt.Println("=============")
		fmt.Printf("Total Active: %d\n", alerts.TotalActiveAlerts)
		fmt.Printf("Critical: %d | High: %d | Medium: %d | Low: %d\n",
			alerts.CriticalAlerts, alerts.HighAlerts, alerts.MediumAlerts, alerts.LowAlerts)

		fmt.Println("\nAlert Details:")
		for _, alert := range alerts.Alerts {
			fmt.Printf("  [%s] %s - %s (%s)\n",
				alert.DetectedAt, alert.Type, alert.Message, alert.Severity)
		}
	},
}

var telemetryCmd = &cobra.Command{
	Use:   "telemetry",
	Short: "Generate telemetry report",
	Run: func(cmd *cobra.Command, args []string) {
		hours, _ := cmd.Flags().GetInt("hours")

		telemetry, err := getTelemetryReport(hours)
		if err != nil {
			log.Fatalf("Error fetching telemetry: %v", err)
		}

		fmt.Printf("Telemetry Report (%d hours)\n", hours)
		fmt.Println("==========================")
		fmt.Printf("Generated: %s\n", telemetry.GeneratedAt)
		fmt.Printf("Total Triggers: %d\n", telemetry.Summary.TotalTriggers)
		fmt.Printf("Anomalies Detected: %d\n", telemetry.Summary.AnomaliesDetected)
		fmt.Printf("Active Alerts: %d\n", telemetry.Summary.ActiveAlerts)
		fmt.Printf("System Health: %.1f%%\n", telemetry.Summary.SystemHealthPercentage)

		fmt.Println("\nMetrics:")
		for key, value := range telemetry.Metrics {
			fmt.Printf("  %s: %v\n", key, value)
		}

		fmt.Println("\nRecommendations:")
		for _, rec := range telemetry.Recommendations {
			fmt.Printf("  - %s\n", rec)
		}
	},
}

var dashboardCmd = &cobra.Command{
	Use:   "dashboard",
	Short: "Display monitoring dashboard",
	Run: func(cmd *cobra.Command, args []string) {
		watch, _ := cmd.Flags().GetBool("watch")
		interval, _ := cmd.Flags().GetInt("interval")

		if watch {
			fmt.Println("Starting live dashboard (Ctrl+C to exit)...")
			for {
				displayDashboard()
				time.Sleep(time.Duration(interval) * time.Second)
				fmt.Print("\033[2J\033[H") // Clear screen
			}
		} else {
			displayDashboard()
		}
	},
}

func init() {
	rootCmd.AddCommand(monitorCmd)

	monitorCmd.AddCommand(healthCmd)
	monitorCmd.AddCommand(anomaliesCmd)
	monitorCmd.AddCommand(alertsCmd)
	monitorCmd.AddCommand(telemetryCmd)
	monitorCmd.AddCommand(dashboardCmd)
	monitorCmd.AddCommand(serveCmd)

	anomaliesCmd.Flags().IntP("hours", "h", 24, "Hours to look back for anomalies")
	telemetryCmd.Flags().IntP("hours", "h", 1, "Hours to include in telemetry report")
	dashboardCmd.Flags().BoolP("watch", "w", false, "Watch mode - continuously update dashboard")
	dashboardCmd.Flags().IntP("interval", "i", 5, "Update interval in seconds for watch mode")
	serveCmd.Flags().String("port", "80", "HTTP port to serve health endpoints on")
}

// serveCmd starts a long-running HTTP server exposing /health/live and
// /health/ready so the SentinelCLI can run as a Kubernetes Deployment.
var serveCmd = &cobra.Command{
	Use:   "serve",
	Short: "Run as a daemon serving health endpoints for Kubernetes",
	Long:  "Starts an HTTP server on --port exposing /health/live and /health/ready for k8s liveness/readiness probes.",
	Run: func(cmd *cobra.Command, args []string) {
		port, _ := cmd.Flags().GetString("port")
		mux := http.NewServeMux()

		mux.HandleFunc("/health/live", func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusOK)
			fmt.Fprintf(w, `{"status":"live","service":"sentinelcli","timestamp":"%s"}`, time.Now().UTC().Format(time.RFC3339))
		})
		mux.HandleFunc("/health/ready", func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusOK)
			fmt.Fprintf(w, `{"status":"ready","service":"sentinelcli","timestamp":"%s"}`, time.Now().UTC().Format(time.RFC3339))
		})
		mux.HandleFunc("/metrics", func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Content-Type", "text/plain")
			w.WriteHeader(http.StatusOK)
			fmt.Fprintf(w, "# sentinelcli metrics\nsentinelcli_up 1\n")
		})

		addr := ":" + port
		log.Printf("SentinelCLI daemon listening on %s", addr)
		if err := http.ListenAndServe(addr, mux); err != nil {
			log.Fatalf("SentinelCLI serve error: %v", err)
		}
	},
}

type SystemHealth struct {
	Status          string                 `json:"status"`
	Timestamp       string                 `json:"timestamp"`
	Version         string                 `json:"version"`
	Environment     string                 `json:"environment"`
	Uptime          string                 `json:"uptime"`
	SystemMetrics   map[string]interface{} `json:"systemMetrics"`
	ComponentStatus map[string]interface{} `json:"componentStatus"`
}

type AnomaliesResponse struct {
	TimeRange               string    `json:"timeRange"`
	TotalAnomalies          int       `json:"totalAnomalies"`
	CriticalAnomalies       int       `json:"criticalAnomalies"`
	HighSeverityAnomalies   int       `json:"highSeverityAnomalies"`
	MediumSeverityAnomalies int       `json:"mediumSeverityAnomalies"`
	Anomalies               []Anomaly `json:"anomalies"`
}

type Anomaly struct {
	Type        string  `json:"type"`
	Description string  `json:"description"`
	Severity    float64 `json:"severity"`
	DetectedAt  string  `json:"detectedAt"`
}

type AlertsResponse struct {
	TotalActiveAlerts int     `json:"totalActiveAlerts"`
	CriticalAlerts    int     `json:"criticalAlerts"`
	HighAlerts        int     `json:"highAlerts"`
	MediumAlerts      int     `json:"mediumAlerts"`
	LowAlerts         int     `json:"lowAlerts"`
	Alerts            []Alert `json:"alerts"`
}

type Alert struct {
	Type       string `json:"type"`
	Message    string `json:"message"`
	Severity   string `json:"severity"`
	DetectedAt string `json:"detectedAt"`
}

type TelemetryResponse struct {
	Period          string                 `json:"period"`
	GeneratedAt     string                 `json:"generatedAt"`
	Summary         TelemetrySummary       `json:"summary"`
	Metrics         map[string]interface{} `json:"metrics"`
	Recommendations []string               `json:"recommendations"`
}

type TelemetrySummary struct {
	TotalTriggers          int     `json:"totalTriggers"`
	AnomaliesDetected      int     `json:"anomaliesDetected"`
	ActiveAlerts           int     `json:"activeAlerts"`
	SystemHealthPercentage float64 `json:"systemHealthPercentage"`
}

type DashboardData struct {
	LastUpdated    string                 `json:"lastUpdated"`
	SystemOverview SystemOverview         `json:"systemOverview"`
	QuickStats     map[string]interface{} `json:"quickStats"`
	RecentAlerts   []Alert                `json:"recentAlerts"`
	TopAnomalies   []Anomaly              `json:"topAnomalies"`
}

type SystemOverview struct {
	Status                 string  `json:"status"`
	SystemHealthPercentage float64 `json:"systemHealthPercentage"`
	ActiveAlerts           int     `json:"activeAlerts"`
	RecentAnomalies        int     `json:"recentAnomalies"`
}

func getSystemHealth() (*SystemHealth, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/monitoring/health", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var health SystemHealth
	if err := json.NewDecoder(resp.Body).Decode(&health); err != nil {
		return nil, err
	}

	return &health, nil
}

func getAnomalies(hours int) (*AnomaliesResponse, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/monitoring/anomalies?hours=%d", apiURL, hours))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var anomalies AnomaliesResponse
	if err := json.NewDecoder(resp.Body).Decode(&anomalies); err != nil {
		return nil, err
	}

	return &anomalies, nil
}

func getActiveAlerts() (*AlertsResponse, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/monitoring/alerts", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var alerts AlertsResponse
	if err := json.NewDecoder(resp.Body).Decode(&alerts); err != nil {
		return nil, err
	}

	return &alerts, nil
}

func getTelemetryReport(hours int) (*TelemetryResponse, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/monitoring/telemetry?hours=%d", apiURL, hours))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var telemetry TelemetryResponse
	if err := json.NewDecoder(resp.Body).Decode(&telemetry); err != nil {
		return nil, err
	}

	return &telemetry, nil
}

func getDashboardData() (*DashboardData, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/monitoring/dashboard", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var dashboard DashboardData
	if err := json.NewDecoder(resp.Body).Decode(&dashboard); err != nil {
		return nil, err
	}

	return &dashboard, nil
}

func displayDashboard() {
	dashboard, err := getDashboardData()
	if err != nil {
		log.Printf("Error fetching dashboard data: %v", err)
		return
	}

	fmt.Println("=== SENTINEL MONITORING DASHBOARD ===")
	fmt.Printf("Last Updated: %s\n", dashboard.LastUpdated)
	fmt.Println()

	fmt.Println("System Overview:")
	fmt.Printf("  Status: %s\n", dashboard.SystemOverview.Status)
	fmt.Printf("  Health: %.1f%%\n", dashboard.SystemOverview.SystemHealthPercentage)
	fmt.Printf("  Active Alerts: %d\n", dashboard.SystemOverview.ActiveAlerts)
	fmt.Printf("  Recent Anomalies: %d\n", dashboard.SystemOverview.RecentAnomalies)
	fmt.Println()

	fmt.Println("Quick Stats:")
	for key, value := range dashboard.QuickStats {
		fmt.Printf("  %s: %v\n", key, value)
	}
	fmt.Println()

	if len(dashboard.RecentAlerts) > 0 {
		fmt.Println("Recent Alerts:")
		for _, alert := range dashboard.RecentAlerts {
			fmt.Printf("  [%s] %s - %s (%s)\n", alert.DetectedAt, alert.Type, alert.Message, alert.Severity)
		}
		fmt.Println()
	}

	if len(dashboard.TopAnomalies) > 0 {
		fmt.Println("Top Anomalies:")
		for _, anomaly := range dashboard.TopAnomalies {
			fmt.Printf("  [%s] %s - %s (%.2f)\n", anomaly.DetectedAt, anomaly.Type, anomaly.Description, anomaly.Severity)
		}
	}
}
