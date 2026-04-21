package cmd

import (
	"fmt"
	"os"

	"github.com/spf13/cobra"
	"github.com/spf13/viper"
)

var cfgFile string

var rootCmd = &cobra.Command{
	Use:   "sentinel",
	Short: "Sentinel CLI - AI-Powered Infrastructure Orchestration",
	Long: `Sentinel CLI provides command-line access to the Sentinel ecosystem,
enabling AI-powered infrastructure orchestration, chaos engineering,
and compliance validation from your terminal.

Built for the KoreNet platform with integrated LICK validation,
Kore.AI safeguards, and SniffSniff monitoring.`,
}

func Execute() error {
	return rootCmd.Execute()
}

// getAPIURL returns the Sentinel API base URL as resolved by Cobra/Viper.
// Precedence (configured in init()): --api-url flag, then the
// SENTINEL_API_URL env var captured into the flag default, then the
// production default. A hardcoded fallback is preserved only for the
// (unexpected) case where viper has not yet been initialised.
func getAPIURL() string {
	if u := viper.GetString("api.url"); u != "" {
		return u
	}
	return "https://sentinelapi.korenet.cloud"
}

func init() {
	cobra.OnInitialize(initConfig)

	rootCmd.PersistentFlags().StringVar(&cfgFile, "config", "", "config file (default is $HOME/.sentinel.yaml)")
	rootCmd.PersistentFlags().String("api-url", os.Getenv("SENTINEL_API_URL"), "Sentinel API base URL")
	if os.Getenv("SENTINEL_API_URL") == "" {
		rootCmd.PersistentFlags().Set("api-url", "https://sentinelapi.korenet.cloud")
	}
	rootCmd.PersistentFlags().String("vault-url", "https://koreconfigsa.vault.azure.net/", "Azure Key Vault URL")
	rootCmd.PersistentFlags().Bool("verbose", false, "Enable verbose output")

	viper.BindPFlag("api.url", rootCmd.PersistentFlags().Lookup("api-url"))
	viper.BindPFlag("vault.url", rootCmd.PersistentFlags().Lookup("vault-url"))
	viper.BindPFlag("verbose", rootCmd.PersistentFlags().Lookup("verbose"))
}

func initConfig() {
	if cfgFile != "" {
		viper.SetConfigFile(cfgFile)
	} else {
		home, err := os.UserHomeDir()
		cobra.CheckErr(err)

		viper.AddConfigPath(home)
		viper.SetConfigType("yaml")
		viper.SetConfigName(".sentinel")
	}

	viper.AutomaticEnv()

	if err := viper.ReadInConfig(); err == nil && viper.GetBool("verbose") {
		fmt.Fprintln(os.Stderr, "Using config file:", viper.ConfigFileUsed())
	}
}
