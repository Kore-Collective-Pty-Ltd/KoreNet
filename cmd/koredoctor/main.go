package main

import (
	"fmt"
	"os"
	"strings"

	"context"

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
			// TODO: Replace with actual namespace discovery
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

func repairCmd(logger *zap.Logger) *cobra.Command {
	return &cobra.Command{
		Use:   "repair",
		Short: "Diagnose and repair missing/crashing pods (mutations require guardrails)",
		Run: func(cmd *cobra.Command, args []string) {
			if !guardrailsPassed() {
				logger.Warn("Guardrails not satisfied. Running in DRY RUN mode.")
				fmt.Println("[DRY RUN] Repairs would be planned, but not applied.")
			} else {
				fmt.Println("[APPLY] Repairs will be performed.")
			}
			// TODO: Implement repair logic
		},
	}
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
	rootCmd.AddCommand(repairCmd(logger))
	rootCmd.AddCommand(reportCmd(logger))

	if err := rootCmd.Execute(); err != nil {
		logger.Fatal("command failed", zap.Error(err))
		os.Exit(1)
	}
}

// Namespace selection logic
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
	// Default: allow kore-* in akskoreneet context
	if contextName == "akskoreneet" && !strings.HasPrefix(ns, "kore-") {
		return false
	}
	return true
}

func matchPattern(ns, pattern string) bool {
	// TODO: Implement glob/regex matching
	return true // placeholder
}
