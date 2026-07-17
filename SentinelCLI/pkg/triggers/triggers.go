package triggers

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"time"

	"github.com/spf13/viper"
)

type KrptTrigger struct {
	ID             string      `json:"id"`
	Type           string      `json:"type"`
	ActionRequired string      `json:"actionRequired"`
	Signature      []byte      `json:"signature"`
	SignerID       string      `json:"signerId"`
	Payload        interface{} `json:"payload"`
	Timestamp      time.Time   `json:"timestamp"`
}

type TriggerResponse struct {
	TriggerId string      `json:"triggerId"`
	Status    string      `json:"status"`
	Data      interface{} `json:"data"`
}

func SendChatTrigger(apiKey, model, prompt string) (string, error) {
	trigger := KrptTrigger{
		Type:           "chat",
		ActionRequired: "AI_CHAT_REQUEST",
		Signature:      []byte(viper.GetString("lick.signature")),
		SignerID:       "cli-user",
		Payload: map[string]interface{}{
			"model":  model,
			"prompt": prompt,
		},
		Timestamp: time.Now().UTC(),
	}

	response, err := sendTrigger(trigger)
	if err != nil {
		return "", err
	}

	if data, ok := response.Data.(map[string]interface{}); ok {
		if resp, ok := data["Response"].(string); ok {
			return resp, nil
		}
	}

	return fmt.Sprintf("Response received: %v", response.Data), nil
}

func SendBicepDeployment(apiKey, template, environment, location string) (string, error) {
	trigger := KrptTrigger{
		Type:           "infrastructure_deployment",
		ActionRequired: "DEPLOY_BICEP_TEMPLATE",
		Signature:      []byte(viper.GetString("lick.signature")),
		SignerID:       "cli-user",
		Payload: map[string]interface{}{
			"template":    template,
			"environment": environment,
			"location":    location,
		},
		Timestamp: time.Now().UTC(),
	}

	response, err := sendTrigger(trigger)
	if err != nil {
		return "", err
	}

	return response.TriggerId, nil
}

func SendHelmDeployment(apiKey, chart, namespace string, replicas int) (string, error) {
	trigger := KrptTrigger{
		Type:           "infrastructure_deployment",
		ActionRequired: "DEPLOY_HELM_CHART",
		Signature:      []byte(viper.GetString("lick.signature")),
		SignerID:       "cli-user",
		Payload: map[string]interface{}{
			"chart":     chart,
			"namespace": namespace,
			"values": map[string]interface{}{
				"replicas": replicas,
			},
		},
		Timestamp: time.Now().UTC(),
	}

	response, err := sendTrigger(trigger)
	if err != nil {
		return "", err
	}

	return response.TriggerId, nil
}

func SendChaosTest(apiKey, testType, duration, target string) (string, error) {
	trigger := KrptTrigger{
		Type:           "chaos_test",
		ActionRequired: "EXECUTE_CHAOS_TEST",
		Signature:      []byte(viper.GetString("lick.signature")),
		SignerID:       "cli-user",
		Payload: map[string]interface{}{
			"testType": testType,
			"duration": duration,
			"target":   target,
		},
		Timestamp: time.Now().UTC(),
	}

	response, err := sendTrigger(trigger)
	if err != nil {
		return "", err
	}

	return response.TriggerId, nil
}

func sendTrigger(trigger KrptTrigger) (*TriggerResponse, error) {
	apiURL := viper.GetString("api.url")
	if apiURL == "" {
		apiURL = viper.GetString("SENTINEL_API_ENDPOINT")
		if apiURL == "" {
			apiURL = "https://sentinelapi.korenet.cloud"
		}
	}

	jsonData, err := json.Marshal(trigger)
	if err != nil {
		return nil, fmt.Errorf("failed to marshal trigger: %w", err)
	}

	req, err := http.NewRequest("POST", apiURL+"/api/krpt/trigger", bytes.NewBuffer(jsonData))
	if err != nil {
		return nil, fmt.Errorf("failed to create request: %w", err)
	}

	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("User-Agent", "Sentinel-CLI/1.0")

	client := &http.Client{Timeout: 30 * time.Second}
	resp, err := client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("failed to send request: %w", err)
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, fmt.Errorf("failed to read response: %w", err)
	}

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("API request failed with status %d: %s", resp.StatusCode, string(body))
	}

	var response TriggerResponse
	if err := json.Unmarshal(body, &response); err != nil {
		return nil, fmt.Errorf("failed to unmarshal response: %w", err)
	}

	return &response, nil
}
