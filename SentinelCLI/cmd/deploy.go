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

var deployCmd = &cobra.Command{
	Use:   "deploy",
	Short: "Deploy infrastructure using Bicep or Helm",
	Long: `Deploy infrastructure components using Azure Bicep templates or Helm charts.
Supports deployment to multiple environments with built-in compliance validation.`,
}

var bicepCmd = &cobra.Command{
	Use:   "bicep",
	Short: "Deploy Azure Bicep template",
	Example: `  # Deploy main infrastructure to production
  sentinel deploy bicep -t main.bicep -e production -l southafricanorth
  
  # Deploy hardened cluster to production
  sentinel deploy bicep -t hardened-cluster.bicep -e production`,
	Run: runBicepDeploy,
}

var helmCmd = &cobra.Command{
	Use:   "helm",
	Short: "Deploy Helm chart",
	Example: `  # Deploy Sentinel API
  sentinel deploy helm -c sentinel-api -n sentinel-prod -r 3
  
  # Deploy monitoring stack
  sentinel deploy helm -c monitoring-stack -n monitoring`,
	Run: runHelmDeploy,
}

var (
	template    string
	environment string
	location    string
	chart       string
	namespace   string
	replicas    int
)

func init() {
	rootCmd.AddCommand(deployCmd)
	deployCmd.AddCommand(bicepCmd)
	deployCmd.AddCommand(helmCmd)

	bicepCmd.Flags().StringVarP(&template, "template", "t", "main.bicep", "Bicep template to deploy")
	bicepCmd.Flags().StringVarP(&environment, "environment", "e", "development", "Target environment")
	bicepCmd.Flags().StringVarP(&location, "location", "l", "southafricanorth", "Azure region")

	helmCmd.Flags().StringVarP(&chart, "chart", "c", "", "Helm chart name (required)")
	helmCmd.Flags().StringVarP(&namespace, "namespace", "n", "default", "Kubernetes namespace")
	helmCmd.Flags().IntVarP(&replicas, "replicas", "r", 3, "Number of replicas")
	helmCmd.MarkFlagRequired("chart")
}

func runBicepDeploy(cmd *cobra.Command, args []string) {
	if viper.GetBool("verbose") {
		fmt.Printf("Deploying Bicep template: %s\n", template)
		fmt.Printf("Environment: %s\n", environment)
		fmt.Printf("Location: %s\n", location)
	}

	secretName := os.Getenv("SENTINEL_API_KEY_NAME")
	if secretName == "" {
		secretName = "SentinelApiKey"
	}
	apiKey, err := vault.GetSecret(secretName)
	if err != nil {
		log.Fatalf("Failed to get API key: %v", err)
	}

	deploymentId, err := triggers.SendBicepDeployment(apiKey, template, environment, location)
	if err != nil {
		log.Fatalf("Bicep deployment failed: %v", err)
	}

	fmt.Printf("🚀 Bicep deployment started successfully!\n")
	fmt.Printf("Deployment ID: %s\n", deploymentId)
	fmt.Printf("Template: %s\n", template)
	fmt.Printf("Environment: %s\n", environment)
	fmt.Printf("Location: %s\n", location)
}

func runHelmDeploy(cmd *cobra.Command, args []string) {
	if viper.GetBool("verbose") {
		fmt.Printf("Deploying Helm chart: %s\n", chart)
		fmt.Printf("Namespace: %s\n", namespace)
		fmt.Printf("Replicas: %d\n", replicas)
	}

	secretName := os.Getenv("SENTINEL_API_KEY_NAME")
	if secretName == "" {
		secretName = "SentinelApiKey"
	}
	apiKey, err := vault.GetSecret(secretName)
	if err != nil {
		log.Fatalf("Failed to get API key: %v", err)
	}

	releaseId, err := triggers.SendHelmDeployment(apiKey, chart, namespace, replicas)
	if err != nil {
		log.Fatalf("Helm deployment failed: %v", err)
	}

	fmt.Printf("⚓ Helm deployment started successfully!\n")
	fmt.Printf("Release ID: %s\n", releaseId)
	fmt.Printf("Chart: %s\n", chart)
	fmt.Printf("Namespace: %s\n", namespace)
	fmt.Printf("Replicas: %d\n", replicas)
}
