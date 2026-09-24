package cmd

import (
	"fmt"
	"github.com/korenet/sentinel-cli/pkg/triggers"
	"github.com/korenet/sentinel-cli/pkg/vault"
	"github.com/spf13/cobra"
	"github.com/spf13/viper"
)

var assistantCmd = &cobra.Command{
	Use:   "assistant",
	Short: "Interactive AI assistant for contextual help",
	Long: `Provides contextual AI assistance based on current CLI context and operations.
The AI assistant can help with:
- Infrastructure deployment guidance
- Security best practices
- Compliance requirements
- Troubleshooting and optimization
- Persona-specific recommendations`,
	Example: `  # Get general assistance
  sentinel assistant
  
  # Get contextual help for deployment
  sentinel assistant --context "bicep deployment"
  
  # Get help with specific operation
  sentinel assistant --context "chaos engineering setup"`,
	Run: runAssistant,
}

var assistantContext string

func init() {
	rootCmd.AddCommand(assistantCmd)
	assistantCmd.Flags().StringVar(&assistantContext, "context", "", "Current operation context for targeted assistance")
}

func runAssistant(cmd *cobra.Command, args []string) {
	if viper.GetBool("verbose") {
		fmt.Printf("🤖 Initializing Sentinel AI Assistant...\n")
		if assistantContext != "" {
			fmt.Printf("Context: %s\n", assistantContext)
		}
	}

	prompt := generateContextualPrompt(assistantContext)
	
	apiKey, err := vault.GetSecret("ModelRouterEndpoint")
	if err != nil {
		fmt.Printf("❌ Failed to get API key: %v\n", err)
		return
	}

	response, err := triggers.SendChatTrigger(apiKey, "world-class-expert", prompt)
	if err != nil {
		fmt.Printf("❌ AI assistant request failed: %v\n", err)
		return
	}

	fmt.Printf("\n🤖 Sentinel AI Assistant:\n")
	fmt.Printf("═══════════════════════════════════════════════════════════\n")
	fmt.Println(response)
	fmt.Printf("═══════════════════════════════════════════════════════════\n")
	
	if assistantContext == "" {
		fmt.Printf("\n💡 Tip: Use --context flag for targeted assistance:\n")
		fmt.Printf("   sentinel assistant --context \"deployment\"\n")
		fmt.Printf("   sentinel assistant --context \"security\"\n")
		fmt.Printf("   sentinel assistant --context \"compliance\"\n")
	}
}

func generateContextualPrompt(context string) string {
	basePrompt := "You are the Sentinel AI Assistant, an expert in infrastructure orchestration, security, compliance, and DevOps. "
	
	if context == "" {
		return basePrompt + "Provide a helpful overview of how you can assist with Sentinel CLI operations, including deployment, monitoring, security, and compliance tasks."
	}
	
	contextualPrompts := map[string]string{
		"deployment": "Provide expert guidance on infrastructure deployment using Bicep templates and Helm charts. Include best practices for zero-downtime deployments.",
		"security": "Provide security best practices for infrastructure and application deployment. Include compliance considerations and threat mitigation strategies.",
		"compliance": "Provide guidance on regulatory compliance including PCI-DSS, GDPR, and banking security standards. Include audit trail requirements.",
		"monitoring": "Provide guidance on system monitoring, alerting, and observability best practices. Include performance optimization recommendations.",
		"chaos": "Provide guidance on chaos engineering practices, including safe failure injection and resilience testing strategies.",
		"personas": "Provide guidance on AI persona management, training optimization, and autonomous alert configuration.",
	}
	
	if specificPrompt, exists := contextualPrompts[context]; exists {
		return basePrompt + specificPrompt
	}
	
	return basePrompt + fmt.Sprintf("Provide expert assistance for: %s. Include practical recommendations and best practices.", context)
}
