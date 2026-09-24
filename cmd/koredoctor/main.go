package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"text/tabwriter"

	"github.com/Kore-Collective-Pty-Ltd/koredoctor/internal/diagnosis"
	"github.com/spf13/cobra"
	"go.uber.org/zap"
)

var (
	contextName             string
	apply                   bool
	forceProd               bool
	confirm                 string
	includeSystemNamespaces bool
	allNamespaces           bool
	namespaces              []string
	namespaceInclude        string
	namespaceExclude        string
)

func scanCmd(logger *zap.Logger) *cobra.Command {
	return &cobra.Command{
		Use:   "scan",
		Short: "Diagnose pending, crashing and image-pull pods (no mutations)",
		Run: func(cmd *cobra.Command, args []string) {
			fmt.Println("[DRY RUN] Scanning for incidents...")
			engine := diagnosis.NewDiagnosisEngine()
			defaultNamespaces := []string{"kore-api", "kore-fabric", "kube-system"}
			targets := getTargetNamespaces(defaultNamespaces)
			if allNamespaces {
				fmt.Println("Scanning all namespaces...")
			} else {
				fmt.Printf("Scanning namespace(s): %s\n", strings.Join(targets, ", "))
			}
			incidents, err := engine.ScanWorkloads(context.Background(), targets)
			if err != nil {
				logger.Error("diagnosis failed", zap.Error(err))
				os.Exit(1)
			}
			fmt.Printf("Found %d incidents.\n", len(incidents))
			for _, inc := range incidents {
				fmt.Printf("- [%s] %s/%s: %s\n", inc.Severity, inc.Namespace, inc.OwnerName, inc.Bucket)
			}
		},
	}
}

func podsCmd(logger *zap.Logger) *cobra.Command {
	return &cobra.Command{
		Use:   "pods",
		Short: "List all pods with their status and count summary",
		Run: func(cmd *cobra.Command, args []string) {
			engine := diagnosis.NewDiagnosisEngine()
			defaultNamespaces := []string{"kore-api", "kore-fabric"}
			targets := getTargetNamespaces(defaultNamespaces)

			summary, err := engine.ListPods(context.Background(), targets)
			if err != nil {
				logger.Error("list pods failed", zap.Error(err))
				os.Exit(1)
			}

			// Print pod table.
			w := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
			fmt.Fprintln(w, "NAMESPACE\tNAME\tSTATUS\tREADY\tRESTARTS\tAGE\tNODE")
			for _, p := range summary.Pods {
				fmt.Fprintf(w, "%s\t%s\t%s\t%s\t%d\t%s\t%s\n",
					p.Namespace, p.Name, p.Status, p.Ready, p.Restarts, p.Age, p.Node)
			}
			w.Flush()

			// Print count summary.
			fmt.Printf("\nTotal: %d pod(s)\n", summary.Total)
			if len(summary.CountByStatus) > 0 {
				fmt.Println("\nCount by status:")
				for status, count := range summary.CountByStatus {
					fmt.Printf("  %-24s %d\n", status, count)
				}
			}
		},
	}
}

func repairCmd(logger *zap.Logger) *cobra.Command {
	var (
		parallelCrashing  int
		parallelImagePull int
	)
	cmd := &cobra.Command{
		Use:   "repair",
		Short: "Diagnose and repair missing/crashing pods (mutations require guardrails)",
		Run: func(cmd *cobra.Command, args []string) {
			dryRun := !guardrailsPassed()
			if dryRun {
				logger.Warn("Guardrails not satisfied. Running in DRY RUN mode.")
				fmt.Println("[DRY RUN] Repairs would be planned, but not applied.")
			} else {
				fmt.Println("[APPLY] Repairs will be performed.")
			}

			engine := diagnosis.NewDiagnosisEngine()
			defaultNamespaces := []string{"kore-api", "kore-fabric"}
			targets := getTargetNamespaces(defaultNamespaces)

			incidents, err := engine.ScanWorkloads(context.Background(), targets)
			if err != nil {
				logger.Error("scan failed", zap.Error(err))
				os.Exit(1)
			}
			fmt.Printf("Found %d incidents to repair.\n", len(incidents))

			crashResults := engine.RepairCrashingPods(context.Background(), incidents, parallelCrashing)
			for _, r := range crashResults {
				if r.Error != nil {
					logger.Error("crash repair failed", zap.String("incident", r.Incident.ID), zap.Error(r.Error))
				} else {
					fmt.Printf("[OK] %s\n", r.ActionTaken)
				}
			}

			imagePullResults := engine.RepairImagePullFailures(context.Background(), incidents, parallelImagePull)
			for _, r := range imagePullResults {
				if r.Error != nil {
					logger.Error("image pull repair failed", zap.String("incident", r.Incident.ID), zap.Error(r.Error))
				} else {
					fmt.Printf("[OK] %s\n", r.ActionTaken)
				}
			}

			total := len(crashResults) + len(imagePullResults)
			fmt.Printf("Repair complete: %d action(s) taken.\n", total)
		},
	}
	cmd.Flags().IntVar(&parallelCrashing, "parallel-crashing", diagnosis.DefaultParallelCrashing,
		"Parallelism for crashing pod repairs")
	cmd.Flags().IntVar(&parallelImagePull, "parallel-image-pull", diagnosis.DefaultParallelImagePull,
		"Parallelism for image pull failure repairs")
	return cmd
}

func serveCmd(logger *zap.Logger) *cobra.Command {
	var listenAddr string
	cmd := &cobra.Command{
		Use:   "serve",
		Short: "Start the koredoctor API HTTP server",
		Long:  "Start the HTTP server exposing GET /api/pods, POST /api/diagnose, POST /api/repair, and GET /api/health.",
		Run: func(cmd *cobra.Command, args []string) {
			mux := http.NewServeMux()

			mux.HandleFunc("/api/health", func(w http.ResponseWriter, r *http.Request) {
				w.Header().Set("Content-Type", "application/json")
				json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
			})

			// GET /api/pods?namespace=kore-api&namespace=kore-fabric
			mux.HandleFunc("/api/pods", func(w http.ResponseWriter, r *http.Request) {
				if r.Method != http.MethodGet {
					http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
					return
				}

				nsParam := r.URL.Query()["namespace"]
				engine := diagnosis.NewDiagnosisEngine()

				summary, err := engine.ListPods(r.Context(), nsParam)
				if err != nil {
					logger.Error("pods API list failed", zap.Error(err))
					http.Error(w, `{"error":"list pods failed"}`, http.StatusInternalServerError)
					return
				}

				w.Header().Set("Content-Type", "application/json")
				if err := json.NewEncoder(w).Encode(summary); err != nil {
					logger.Error("pods API encode failed", zap.Error(err))
				}
			})

			// POST /api/diagnose
			// Body: {"namespaces":["kore-api"],"parallel":40,"dryRun":false}
			mux.HandleFunc("/api/diagnose", func(w http.ResponseWriter, r *http.Request) {
				if r.Method != http.MethodPost {
					http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
					return
				}

				var req struct {
					Namespaces    []string `json:"namespaces"`
					AllNamespaces bool     `json:"allNamespaces"`
					Parallelism   int      `json:"parallel"`
					DryRun        bool     `json:"dryRun"`
				}
				if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
					http.Error(w, `{"error":"invalid request body"}`, http.StatusBadRequest)
					return
				}

				// allNamespaces=true → pass nil to engine (scans every namespace).
				// Otherwise fall back to explicit list or the default set.
				var scanNamespaces []string
				if !req.AllNamespaces {
					if len(req.Namespaces) > 0 {
						scanNamespaces = req.Namespaces
					} else {
						scanNamespaces = []string{"kore-api", "kore-fabric"}
					}
				}
				if req.Parallelism <= 0 {
					// DIAGNOSE_PARALLELISM env var overrides the default (40).
					// Unlike /api/repair which uses separate parallelism per bucket,
					// diagnose applies a single concurrency value to all repair buckets.
					req.Parallelism = envInt("DIAGNOSE_PARALLELISM", diagnosis.DefaultParallelDiagnose)
				}

				engine := diagnosis.NewDiagnosisEngine()

				result, err := engine.DiagnoseAndRepair(r.Context(), scanNamespaces, req.Parallelism)
				if err != nil {
					logger.Error("diagnose API failed", zap.Error(err))
					http.Error(w, `{"error":"diagnose failed"}`, http.StatusInternalServerError)
					return
				}

				type repairDTO struct {
					IncidentID  string `json:"incidentId"`
					ActionTaken string `json:"actionTaken,omitempty"`
					Error       string `json:"error,omitempty"`
				}
				toDTO := func(results []diagnosis.RepairResult) []repairDTO {
					out := make([]repairDTO, 0, len(results))
					for _, res := range results {
						d := repairDTO{IncidentID: res.Incident.ID, ActionTaken: res.ActionTaken}
						if res.Error != nil {
							d.Error = res.Error.Error()
						}
						out = append(out, d)
					}
					return out
				}

				type diagnoseResponse struct {
					IncidentCount    int                  `json:"incidentCount"`
					PendingCount     int                  `json:"pendingCount"`
					Incidents        []diagnosis.Incident `json:"incidents"`
					CrashRepairs     []repairDTO          `json:"crashRepairs"`
					ImagePullRepairs []repairDTO          `json:"imagePullRepairs"`
					TotalRepairs     int                  `json:"totalRepairs"`
					Parallelism      int                  `json:"parallelism"`
					AllNamespaces    bool                 `json:"allNamespaces"`
					DryRun           bool                 `json:"dryRun"`
				}
				resp := diagnoseResponse{
					IncidentCount:    result.IncidentCount,
					PendingCount:     result.PendingCount,
					Incidents:        result.Incidents,
					CrashRepairs:     toDTO(result.CrashRepairs),
					ImagePullRepairs: toDTO(result.ImagePullRepairs),
					TotalRepairs:     result.TotalRepairs,
					Parallelism:      result.Parallelism,
					AllNamespaces:    req.AllNamespaces,
					DryRun:           req.DryRun,
				}
				if resp.Incidents == nil {
					resp.Incidents = []diagnosis.Incident{}
				}

				w.Header().Set("Content-Type", "application/json")
				if err := json.NewEncoder(w).Encode(resp); err != nil {
					logger.Error("diagnose API encode failed", zap.Error(err))
				}
			})

			mux.HandleFunc("/api/repair", func(w http.ResponseWriter, r *http.Request) {
				if r.Method != http.MethodPost {
					http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
					return
				}

				var req struct {
					Namespaces        []string `json:"namespaces"`
					AllNamespaces     bool     `json:"allNamespaces"`
					ParallelCrashing  int      `json:"parallelCrashing"`
					ParallelImagePull int      `json:"parallelImagePull"`
					DryRun            bool     `json:"dryRun"`
				}
				if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
					http.Error(w, `{"error":"invalid request body"}`, http.StatusBadRequest)
					return
				}

				var scanNamespaces []string
				if !req.AllNamespaces {
					if len(req.Namespaces) > 0 {
						scanNamespaces = req.Namespaces
					} else {
						scanNamespaces = []string{"kore-api", "kore-fabric"}
					}
				}
				if req.ParallelCrashing <= 0 {
					req.ParallelCrashing = envInt("REPAIR_PARALLEL_CRASHING", diagnosis.DefaultParallelCrashing)
				}
				if req.ParallelImagePull <= 0 {
					req.ParallelImagePull = envInt("REPAIR_PARALLEL_IMAGE_PULL", diagnosis.DefaultParallelImagePull)
				}

				engine := diagnosis.NewDiagnosisEngine()

				incidents, err := engine.ScanWorkloads(r.Context(), scanNamespaces)
				if err != nil {
					logger.Error("repair API scan failed", zap.Error(err))
					http.Error(w, `{"error":"scan failed"}`, http.StatusInternalServerError)
					return
				}

				crashResults := engine.RepairCrashingPods(r.Context(), incidents, req.ParallelCrashing)
				imagePullResults := engine.RepairImagePullFailures(r.Context(), incidents, req.ParallelImagePull)

				type resultDTO struct {
					IncidentID  string `json:"incidentId"`
					ActionTaken string `json:"actionTaken,omitempty"`
					Error       string `json:"error,omitempty"`
				}
				toDTO := func(results []diagnosis.RepairResult) []resultDTO {
					out := make([]resultDTO, 0, len(results))
					for _, res := range results {
						d := resultDTO{IncidentID: res.Incident.ID, ActionTaken: res.ActionTaken}
						if res.Error != nil {
							d.Error = res.Error.Error()
						}
						out = append(out, d)
					}
					return out
				}

				type repairResponse struct {
					IncidentsFound    int         `json:"incidentsFound"`
					CrashRepairs      []resultDTO `json:"crashRepairs"`
					ImagePullRepairs  []resultDTO `json:"imagePullRepairs"`
					ParallelCrashing  int         `json:"parallelCrashing"`
					ParallelImagePull int         `json:"parallelImagePull"`
					DryRun            bool        `json:"dryRun"`
				}
				resp := repairResponse{
					IncidentsFound:    len(incidents),
					CrashRepairs:      toDTO(crashResults),
					ImagePullRepairs:  toDTO(imagePullResults),
					ParallelCrashing:  req.ParallelCrashing,
					ParallelImagePull: req.ParallelImagePull,
					DryRun:            req.DryRun,
				}

				w.Header().Set("Content-Type", "application/json")
				if err := json.NewEncoder(w).Encode(resp); err != nil {
					logger.Error("repair API encode response failed", zap.Error(err))
				}
			})

			logger.Info("starting koredoctor API", zap.String("addr", listenAddr))
			if err := http.ListenAndServe(listenAddr, mux); err != nil {
				logger.Fatal("API server error", zap.Error(err))
			}
		},
	}
	cmd.Flags().StringVar(&listenAddr, "listen", ":8080", "HTTP listen address for the API")
	return cmd
}

func reportCmd(logger *zap.Logger) *cobra.Command {
	return &cobra.Command{
		Use:   "report",
		Short: "Generate consolidated report from last run",
		Run: func(cmd *cobra.Command, args []string) {
			fmt.Println("Generating report...")
			ctx := context.Background()
			engine := diagnosis.NewDiagnosisEngine()
			defaultNamespaces := []string{"default", "korenet", "kore-api", "kore-fabric", "kube-system"}
			targets := getTargetNamespaces(defaultNamespaces)
			incidents, err := engine.ScanWorkloads(ctx, targets)
			if err != nil {
				fmt.Fprintf(os.Stderr, "ERROR: report generation failed: %v\n", err)
				os.Exit(1)
			}
			w := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
			fmt.Fprintln(w, "\n=== KoreDoctor Consolidated Report ===")
			fmt.Fprintln(w, "SEVERITY\tNAMESPACE\tOWNER\tBUCKET\tPODS")
			for _, inc := range incidents {
				pods := strings.Join(inc.PodNames, ",")
				if pods == "" {
					pods = "-"
				}
				fmt.Fprintf(w, "%s\t%s\t%s\t%s\t%s\n",
					inc.Severity, inc.Namespace, inc.OwnerName, inc.Bucket, pods)
			}
			w.Flush()
			if len(incidents) == 0 {
				fmt.Println("All pods healthy — no incidents found.")
			} else {
				fmt.Printf("\nTotal incidents: %d\n", len(incidents))
			}
		},
	}
}

func diagnoseCmd(logger *zap.Logger) *cobra.Command {
	var parallelism int
	cmd := &cobra.Command{
		Use:   "diagnose",
		Short: "Diagnose then repair all incident types (Pending + CrashLoop + ImagePull) in a single pass",
		Long: `diagnose scans all target namespaces for unhealthy pods — Pending (unschedulable),
CrashLoopBackOff, and ImagePullBackOff — prints a full incident report, then repairs
every actionable incident concurrently using the configured parallelism (default: 40).
Pending-only incidents are reported but not mutated. Mutations require guardrails (--apply).
Use -A / --all-namespaces to scan every namespace in the cluster.`,
		Run: func(cmd *cobra.Command, args []string) {
			dryRun := !guardrailsPassed()
			if dryRun {
				logger.Warn("Guardrails not satisfied. Running in DRY RUN mode.")
				fmt.Println("[DRY RUN] Diagnosis will run; repairs will be simulated but not applied.")
			} else {
				fmt.Println("[APPLY] Diagnosis will run and repairs will be applied.")
			}

			engine := diagnosis.NewDiagnosisEngine()
			defaultNamespaces := []string{"kore-api", "kore-fabric"}
			targets := getTargetNamespaces(defaultNamespaces)

			if allNamespaces || len(targets) == 0 {
				fmt.Printf("Scanning all namespaces with parallelism=%d...\n", parallelism)
			} else {
				fmt.Printf("Scanning namespace(s) [%s] with parallelism=%d...\n",
					strings.Join(targets, ", "), parallelism)
			}

			result, err := engine.DiagnoseAndRepair(context.Background(), targets, parallelism)
			if err != nil {
				logger.Error("diagnose failed", zap.Error(err))
				os.Exit(1)
			}

			// ── Incident summary ──────────────────────────────────────────────
			fmt.Printf("\nFound %d incident(s) (%d pending, %d actionable):\n",
				result.IncidentCount, result.PendingCount, result.IncidentCount-result.PendingCount)
			for _, inc := range result.Incidents {
				fmt.Printf("  [%s] %s/%s  bucket=%s\n",
					inc.Severity, inc.Namespace, inc.OwnerName, inc.Bucket)
			}

			// ── Repair results ────────────────────────────────────────────────
			fmt.Printf("\nCrash-loop repairs (%d):\n", len(result.CrashRepairs))
			for _, r := range result.CrashRepairs {
				if r.Error != nil {
					logger.Error("crash repair failed",
						zap.String("incident", r.Incident.ID), zap.Error(r.Error))
					fmt.Printf("  [ERR] %s: %v\n", r.Incident.ID, r.Error)
				} else {
					fmt.Printf("  [OK]  %s\n", r.ActionTaken)
				}
			}

			fmt.Printf("\nImage-pull repairs (%d):\n", len(result.ImagePullRepairs))
			for _, r := range result.ImagePullRepairs {
				if r.Error != nil {
					logger.Error("image pull repair failed",
						zap.String("incident", r.Incident.ID), zap.Error(r.Error))
					fmt.Printf("  [ERR] %s: %v\n", r.Incident.ID, r.Error)
				} else {
					fmt.Printf("  [OK]  %s\n", r.ActionTaken)
				}
			}

			if result.PendingCount > 0 {
				fmt.Printf("\nPending pods (no repair — investigate scheduling):\n")
				for _, inc := range result.Incidents {
					if inc.Bucket != diagnosis.BucketPending {
						continue
					}
					fmt.Printf("  [%s] %s/%s  reasons=%s\n",
						inc.Severity, inc.Namespace, inc.OwnerName,
						strings.Join(inc.Symptoms, ","))
				}
			}

			fmt.Printf("\nDiagnose complete: %d incident(s) found (%d pending), %d repair(s) executed at parallelism=%d.\n",
				result.IncidentCount, result.PendingCount, result.TotalRepairs, result.Parallelism)
		},
	}
	cmd.Flags().IntVar(&parallelism, "parallel", diagnosis.DefaultParallelDiagnose,
		"Concurrency for all repair buckets (crash-loop + image-pull)")
	return cmd
}

func guardrailsPassed() bool {
	prodContexts := []string{"akskoreneet", "prod", "production", "main"}
	ctx := strings.ToLower(contextName)
	for _, prod := range prodContexts {
		if strings.Contains(ctx, prod) {
			return apply && forceProd && confirm == "I_UNDERSTAND_KOREDOCTOR_WILL_MUTATE_AKSKORENEET"
		}
	}
	return apply
}

func main() {
	logger, _ := zap.NewProduction()
	defer logger.Sync()

	rootCmd := &cobra.Command{
		Use:   "koredoctor",
		Short: "Production-grade Kubernetes diagnosis and self-healing utility for AKS",
	}

	rootCmd.PersistentFlags().StringVar(&contextName, "context", "", "Kubernetes context to use (default: auto-select akskoreneet if present)")
	rootCmd.PersistentFlags().BoolVar(&apply, "apply", false, "Apply repairs (default: dry run)")
	rootCmd.PersistentFlags().BoolVar(&forceProd, "force-prod", false, "Allow mutation in production context")
	rootCmd.PersistentFlags().StringVar(&confirm, "confirm", "", "Confirmation string required for prod mutation")
	rootCmd.PersistentFlags().BoolVar(&includeSystemNamespaces, "include-system-namespaces", false, "Include system namespaces for mutation (default: false)")
	rootCmd.PersistentFlags().BoolVarP(&allNamespaces, "all-namespaces", "A", false, "Scan all namespaces in the cluster (overrides --namespace)")
	rootCmd.PersistentFlags().StringSliceVar(&namespaces, "namespace", nil, "Target namespace(s) (repeatable)")
	rootCmd.PersistentFlags().StringVar(&namespaceInclude, "namespace-include", "", "Namespace include pattern (glob, e.g. 'kore-*')")
	rootCmd.PersistentFlags().StringVar(&namespaceExclude, "namespace-exclude", "", "Namespace exclude pattern (glob, e.g. 'kube-*')")

	rootCmd.AddCommand(scanCmd(logger))
	rootCmd.AddCommand(podsCmd(logger))
	rootCmd.AddCommand(diagnoseCmd(logger))
	rootCmd.AddCommand(repairCmd(logger))
	rootCmd.AddCommand(serveCmd(logger))
	rootCmd.AddCommand(reportCmd(logger))

	if err := rootCmd.Execute(); err != nil {
		logger.Fatal("command failed", zap.Error(err))
		os.Exit(1)
	}
}

func getTargetNamespaces(defaultNamespaces []string) []string {
	// --all-namespaces / -A: pass nil to the engine; it will use metav1.NamespaceAll.
	if allNamespaces {
		return nil
	}
	if len(namespaces) > 0 {
		return namespaces
	}
	var targets []string
	for _, ns := range defaultNamespaces {
		if isNamespaceAllowed(ns) {
			targets = append(targets, ns)
		}
	}
	return targets
}

func isNamespaceAllowed(ns string) bool {
	if !includeSystemNamespaces {
		deny := []string{"kube-system", "gatekeeper-system", "cert-manager", "monitoring"}
		for _, d := range deny {
			if ns == d || strings.HasPrefix(ns, "ingress-") {
				return false
			}
		}
	}
	if namespaceInclude != "" && !matchPattern(ns, namespaceInclude) {
		return false
	}
	if namespaceExclude != "" && matchPattern(ns, namespaceExclude) {
		return false
	}
	if contextName == "akskoreneet" && !strings.HasPrefix(ns, "kore-") {
		return false
	}
	return true
}

func matchPattern(ns, pattern string) bool {
	if pattern == "" {
		return true
	}
	matched, err := filepath.Match(pattern, ns)
	if err != nil {
		return strings.Contains(ns, pattern)
	}
	return matched
}

// envInt reads an integer from an environment variable, returning defaultVal if
// the variable is absent or non-numeric.
func envInt(key string, defaultVal int) int {
	if s := os.Getenv(key); s != "" {
		if v, err := strconv.Atoi(s); err == nil && v > 0 {
			return v
		}
	}
	return defaultVal
}
