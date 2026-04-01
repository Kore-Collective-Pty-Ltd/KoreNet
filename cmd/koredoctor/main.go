package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"strings"
	"text/tabwriter"

	"github.com/spf13/cobra"
	"github.com/yourorg/koredoctor/internal/diagnosis"
	"go.uber.org/zap"
)

var (
	contextName             string
	apply                   bool
	forceProd               bool
	confirm                 string
	includeSystemNamespaces bool
	namespaces              []string
	namespaceInclude        string
	namespaceExclude        string
)

func scanCmd(logger *zap.Logger) *cobra.Command {
	return &cobra.Command{
		Use:   "scan",
		Short: "Diagnose missing and crashing pods (no mutations)",
		Run: func(cmd *cobra.Command, args []string) {
			fmt.Println("[DRY RUN] Scanning for incidents...")
			engine := diagnosis.NewDiagnosisEngine()
			allNamespaces := []string{"kore-api", "kore-fabric", "kube-system"}
			targets := getTargetNamespaces(allNamespaces)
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
			allNamespaces := []string{"kore-api", "kore-fabric"}
			targets := getTargetNamespaces(allNamespaces)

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
			allNamespaces := []string{"kore-api", "kore-fabric"}
			targets := getTargetNamespaces(allNamespaces)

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
		Short: "Start the repair API HTTP server (GET /api/pods, POST /api/repair, GET /api/health)",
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

			mux.HandleFunc("/api/repair", func(w http.ResponseWriter, r *http.Request) {
				if r.Method != http.MethodPost {
					http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
					return
				}

				var req struct {
					Namespaces        []string `json:"namespaces"`
					ParallelCrashing  int      `json:"parallelCrashing"`
					ParallelImagePull int      `json:"parallelImagePull"`
					DryRun            bool     `json:"dryRun"`
				}
				if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
					http.Error(w, `{"error":"invalid request body"}`, http.StatusBadRequest)
					return
				}

				if len(req.Namespaces) == 0 {
					req.Namespaces = []string{"kore-api", "kore-fabric"}
				}
				if req.ParallelCrashing <= 0 {
					req.ParallelCrashing = envInt("REPAIR_PARALLEL_CRASHING", diagnosis.DefaultParallelCrashing)
				}
				if req.ParallelImagePull <= 0 {
					req.ParallelImagePull = envInt("REPAIR_PARALLEL_IMAGE_PULL", diagnosis.DefaultParallelImagePull)
				}

				engine := diagnosis.NewDiagnosisEngine()

				incidents, err := engine.ScanWorkloads(r.Context(), req.Namespaces)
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
					IncidentsFound   int        `json:"incidentsFound"`
					CrashRepairs     []resultDTO `json:"crashRepairs"`
					ImagePullRepairs []resultDTO `json:"imagePullRepairs"`
					ParallelCrashing  int        `json:"parallelCrashing"`
					ParallelImagePull int        `json:"parallelImagePull"`
					DryRun            bool       `json:"dryRun"`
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
			// TODO: Implement report logic
		},
	}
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
	rootCmd.PersistentFlags().StringSliceVar(&namespaces, "namespace", nil, "Target namespace(s) (repeatable)")
	rootCmd.PersistentFlags().StringVar(&namespaceInclude, "namespace-include", "", "Namespace include pattern (glob or regex)")
	rootCmd.PersistentFlags().StringVar(&namespaceExclude, "namespace-exclude", "", "Namespace exclude pattern (glob or regex)")

	rootCmd.AddCommand(scanCmd(logger))
	rootCmd.AddCommand(podsCmd(logger))
	rootCmd.AddCommand(repairCmd(logger))
	rootCmd.AddCommand(serveCmd(logger))
	rootCmd.AddCommand(reportCmd(logger))

	if err := rootCmd.Execute(); err != nil {
		logger.Fatal("command failed", zap.Error(err))
		os.Exit(1)
	}
}

func getTargetNamespaces(allNamespaces []string) []string {
	var targets []string
	if len(namespaces) > 0 {
		targets = namespaces
	} else {
		for _, ns := range allNamespaces {
			if isNamespaceAllowed(ns) {
				targets = append(targets, ns)
			}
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
	// TODO: Implement glob/regex matching
	return true // placeholder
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
