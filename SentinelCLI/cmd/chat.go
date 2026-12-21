package cmd

import (
	"fmt"
	"log"

	"github.com/korenet/sentinel-cli/pkg/triggers"
	"github.com/korenet/sentinel-cli/pkg/vault"
	"github.com/spf13/cobra"
	"github.com/spf13/viper"
)

var chatCmd = &cobra.Command{
	Use:   "chat",
	Short: "Initiate AI chat session",
	Long: `Send a message to the AI models available in the Sentinel ecosystem.
Supports GPT-4o, GPT-4o Mini, Model Router, DALL-E 3, and Sora video generation.`,
	Example: `  # Chat with GPT-4o Mini (default)
  sentinel chat -p "Explain zero-downtime deployments"
  
  # Use GPT-4o for advanced reasoning
  sentinel chat -m gpt-4o -p "Design a chaos engineering strategy"
  
  # Generate an image with DALL-E 3
  sentinel chat -m dalle-3 -p "Corporate team in a futuristic control room"
  
  # Generate a video with Sora
  sentinel chat -m sora-1 -p "Time-lapse of infrastructure deployment"`,
	Run: runChat,
}

var (
	model  string
	prompt string
)

func init() {
	rootCmd.AddCommand(chatCmd)

	chatCmd.Flags().StringVarP(&model, "model", "m", "gpt-4o-mini", "AI model to use (gpt-4o-mini, gpt-4o, model-router, dalle-3, sora-1)")
	chatCmd.Flags().StringVarP(&prompt, "prompt", "p", "", "Chat prompt (required)")
	chatCmd.MarkFlagRequired("prompt")
}

func runChat(cmd *cobra.Command, args []string) {
	if viper.GetBool("verbose") {
		fmt.Printf("Sending chat request to model: %s\n", model)
		fmt.Printf("Prompt: %s\n", prompt)
	}

	apiKey, err := vault.GetSecret("ModelRouterEndpoint")
	if err != nil {
		log.Fatalf("Failed to get API key: %v", err)
	}

	response, err := triggers.SendChatTrigger(apiKey, model, prompt)
	if err != nil {
		log.Fatalf("Chat request failed: %v", err)
	}

	fmt.Printf("\n🤖 %s Response:\n", model)
	fmt.Printf("─────────────────────────────────────\n")
	fmt.Println(response)
	fmt.Printf("─────────────────────────────────────\n")
}
