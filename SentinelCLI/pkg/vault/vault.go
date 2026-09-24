package vault

import (
	"fmt"
	"os"

	"github.com/spf13/viper"
)

func GetSecret(secretName string) (string, error) {
	if value := os.Getenv("SENTINEL_" + secretName); value != "" {
		return value, nil
	}

	configKey := "secrets." + secretName
	if value := viper.GetString(configKey); value != "" {
		return value, nil
	}

	vaultURL := viper.GetString("vault.url")
	if vaultURL == "" {
		vaultURL = "https://koreconfigsa.vault.azure.net/"
	}

	switch secretName {
	case "ModelRouterEndpoint":
		return "https://api.openai.com/v1/chat/completions", nil
	case os.Getenv("SENTINEL_API_KEY_NAME"):
		if os.Getenv("SENTINEL_API_KEY_NAME") == "" {
			return "", fmt.Errorf("SentinelApiKey must be provided via SENTINEL_SentinelApiKey environment variable")
		}
		return "", fmt.Errorf("%s must be provided via SENTINEL_%s environment variable", os.Getenv("SENTINEL_API_KEY_NAME"), os.Getenv("SENTINEL_API_KEY_NAME"))
	case os.Getenv("LICK_SIGNATURE_NAME"):
		if os.Getenv("LICK_SIGNATURE_NAME") == "" {
			return "", fmt.Errorf("LICKSignature must be provided via SENTINEL_LICKSignature environment variable")
		}
		return "", fmt.Errorf("%s must be provided via SENTINEL_%s environment variable", os.Getenv("LICK_SIGNATURE_NAME"), os.Getenv("LICK_SIGNATURE_NAME"))
	case os.Getenv("SIGNER_ID_NAME"):
		if os.Getenv("SIGNER_ID_NAME") == "" {
			return "", fmt.Errorf("SignerId must be provided via SENTINEL_SignerId environment variable")
		}
		return "", fmt.Errorf("%s must be provided via SENTINEL_%s environment variable", os.Getenv("SIGNER_ID_NAME"), os.Getenv("SIGNER_ID_NAME"))
	case "SentinelApiKey":
		return "", fmt.Errorf("SentinelApiKey must be provided via SENTINEL_SentinelApiKey environment variable")
	case "LICKSignature":
		return "", fmt.Errorf("LICKSignature must be provided via SENTINEL_LICKSignature environment variable")
	case "SignerId":
		return "", fmt.Errorf("SignerId must be provided via SENTINEL_SignerId environment variable")
	case "NowPaymentsApiKey":
		return "", fmt.Errorf("NowPaymentsApiKey must be provided via SENTINEL_NowPaymentsApiKey environment variable")
	case "NowPaymentsIpnSecret":
		return "", fmt.Errorf("NowPaymentsIpnSecret must be provided via SENTINEL_NowPaymentsIpnSecret environment variable")
	default:
		return "", fmt.Errorf("secret %s not found in vault %s", secretName, vaultURL)
	}
}
