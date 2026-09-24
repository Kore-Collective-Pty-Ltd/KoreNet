package cmd

import (
	"fmt"
	"log"
	"os"

	"github.com/korenet/sentinel-cli/pkg/triggers"
	"github.com/korenet/sentinel-cli/pkg/vault"
	"github.com/spf13/cobra"
	"github.com/spf13/viper"
)

var chaosCmd = &cobra.Command{
	Use:   "chaos",
	Short: "Execute chaos engineering tests",
	Long: `Execute chaos engineering tests to validate system resilience.
The Trickster persona will orchestrate various failure scenarios to ensure
your infrastructure can handle unexpected disruptions.`,
	Example: `  # Network partition test for 5 minutes
  sentinel chaos -t network_partition -d 5m --target sentinel-api

  # Pod failure test
  sentinel chaos -t pod_failure -d 2m --target web-frontend

  # CPU stress test
  sentinel chaos -t cpu_stress -d 10m --target gpu-workloads`,
	Run: runChaosTest,
}

var (
	testType string
	duration string
	target   string
)

func init() {
	rootCmd.AddCommand(chaosCmd)

	chaosCmd.Flags().StringVarP(&testType, "type", "t", "network_partition", "Chaos test type (network_partition, pod_failure, cpu_stress, memory_stress, disk_failure)")
	chaosCmd.Flags().StringVarP(&duration, "duration", "d", "5m", "Test duration (e.g., 1m, 5m, 10m)")
	chaosCmd.Flags().StringVar(&target, "target", "sentinel-api", "Target service or component")
}

func runChaosTest(cmd *cobra.Command, args []string) {
	if viper.GetBool("verbose") {
		fmt.Printf("🔥 The Trickster is preparing chaos test...\n")
		fmt.Printf("Test Type: %s\n", testType)
		fmt.Printf("Duration: %s\n", duration)
		fmt.Printf("Target: %s\n", target)
	}

	secretName := os.Getenv("SENTINEL_API_KEY_NAME")
	if secretName == "" {
		secretName = "SentinelApiKey"
	}
	apiKey, err := vault.GetSecret(secretName)
	if err != nil {
		log.Fatalf("Failed to get API key: %v", err)
	}

	testId, err := triggers.SendChaosTest(apiKey, testType, duration, target)
	if err != nil {
		log.Fatalf("Chaos test failed to start: %v", err)
	}

	fmt.Printf("🎭 The Trickster has initiated chaos test!\n")
	fmt.Printf("Test ID: %s\n", testId)
	fmt.Printf("Type: %s\n", testType)
	fmt.Printf("Duration: %s\n", duration)
	fmt.Printf("Target: %s\n", target)
	fmt.Printf("\n⚠️  Monitor your systems closely during this test.\n")
	fmt.Printf("The Trickster will ensure your infrastructure proves its resilience!\n")
}
