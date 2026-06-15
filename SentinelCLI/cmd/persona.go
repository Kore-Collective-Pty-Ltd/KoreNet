package cmd

import (
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"strings"

	"github.com/spf13/cobra"
)

var personaCmd = &cobra.Command{
	Use:   "persona",
	Short: "Manage AI personas",
	Long:  `Manage AI personas including training, activation, and status monitoring`,
}

var listPersonasCmd = &cobra.Command{
	Use:   "list",
	Short: "List all available personas",
	Run: func(cmd *cobra.Command, args []string) {
		personas, err := getPersonas()
		if err != nil {
			log.Fatalf("Error fetching personas: %v", err)
		}

		fmt.Println("Available AI Personas:")
		fmt.Println("=====================")
		for _, persona := range personas {
			fmt.Printf("Name: %s\n", persona.Name)
			fmt.Printf("Role: %s\n", persona.Role)
			fmt.Printf("Status: %s\n", persona.Status)
			fmt.Printf("Training: %d%%\n", persona.TrainingCompletion)
			fmt.Println("---")
		}
	},
}

var trainPersonaCmd = &cobra.Command{
	Use:   "train [persona-name]",
	Short: "Train a specific persona",
	Args:  cobra.ExactArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		personaName := args[0]
		module, _ := cmd.Flags().GetString("module")
		all, _ := cmd.Flags().GetBool("all")

		fmt.Printf("Starting training for persona: %s\n", personaName)

		var payload map[string]interface{}
		if all {
			payload = map[string]interface{}{
				"RunAllModules": true,
			}
		} else if module != "" {
			payload = map[string]interface{}{
				"ModuleName": module,
			}
		} else {
			payload = map[string]interface{}{
				"RunAllModules": true,
			}
		}

		result, err := trainPersona(personaName, payload)
		if err != nil {
			log.Fatalf("Training failed: %v", err)
		}

		fmt.Printf("Training completed successfully!\n")
		fmt.Printf("Results: %s\n", result)
	},
}

var activatePersonaCmd = &cobra.Command{
	Use:   "activate [persona-name]",
	Short: "Activate a persona",
	Args:  cobra.ExactArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		personaName := args[0]
		
		fmt.Printf("Activating persona: %s\n", personaName)
		
		result, err := activatePersona(personaName)
		if err != nil {
			log.Fatalf("Activation failed: %v", err)
		}

		fmt.Printf("Persona activated successfully!\n")
		fmt.Printf("Result: %s\n", result)
	},
}

var deactivatePersonaCmd = &cobra.Command{
	Use:   "deactivate [persona-name]",
	Short: "Deactivate a persona",
	Args:  cobra.ExactArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		personaName := args[0]
		
		fmt.Printf("Deactivating persona: %s\n", personaName)
		
		result, err := deactivatePersona(personaName)
		if err != nil {
			log.Fatalf("Deactivation failed: %v", err)
		}

		fmt.Printf("Persona deactivated successfully!\n")
		fmt.Printf("Result: %s\n", result)
	},
}

var statusPersonaCmd = &cobra.Command{
	Use:   "status [persona-name]",
	Short: "Get detailed status of a persona",
	Args:  cobra.ExactArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		personaName := args[0]
		
		persona, err := getPersonaDetails(personaName)
		if err != nil {
			log.Fatalf("Error fetching persona details: %v", err)
		}

		fmt.Printf("Persona Details: %s\n", persona.Name)
		fmt.Println("===================")
		fmt.Printf("Role: %s\n", persona.Role)
		fmt.Printf("Description: %s\n", persona.Description)
		fmt.Printf("Status: %s\n", persona.Status)
		fmt.Printf("Training Progress: %d%%\n", persona.TrainingCompletion)
		fmt.Printf("Last Training: %s\n", persona.LastTrainingDate)
		
		fmt.Println("\nSpecialties:")
		for _, specialty := range persona.Specialties {
			fmt.Printf("  - %s\n", specialty)
		}
		
		fmt.Println("\nTraining Modules:")
		for _, module := range persona.TrainingModules {
			fmt.Printf("  - %s (%s)\n", module.Name, module.Difficulty)
			fmt.Printf("    %s\n", module.Description)
		}

		if len(persona.Metrics) > 0 {
			fmt.Println("\nPerformance Metrics:")
			for key, value := range persona.Metrics {
				fmt.Printf("  %s: %v\n", key, value)
			}
		}
	},
}

func init() {
	rootCmd.AddCommand(personaCmd)
	
	personaCmd.AddCommand(listPersonasCmd)
	personaCmd.AddCommand(trainPersonaCmd)
	personaCmd.AddCommand(activatePersonaCmd)
	personaCmd.AddCommand(deactivatePersonaCmd)
	personaCmd.AddCommand(statusPersonaCmd)

	trainPersonaCmd.Flags().StringP("module", "m", "", "Specific module to train")
	trainPersonaCmd.Flags().BoolP("all", "a", false, "Train all modules")
}

type Persona struct {
	Name               string                 `json:"name"`
	Role               string                 `json:"role"`
	Description        string                 `json:"description"`
	Status             string                 `json:"status"`
	TrainingCompletion int                    `json:"trainingCompletionPercentage"`
	LastTrainingDate   string                 `json:"lastTrainingDate"`
	Specialties        []string               `json:"specialties"`
	TrainingModules    []TrainingModule       `json:"trainingModules"`
	Metrics            map[string]interface{} `json:"metrics"`
}

type TrainingModule struct {
	Name        string `json:"name"`
	Description string `json:"description"`
	Difficulty  string `json:"difficulty"`
}

func getPersonas() ([]Persona, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/persona", apiURL))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var personas []Persona
	if err := json.NewDecoder(resp.Body).Decode(&personas); err != nil {
		return nil, err
	}

	return personas, nil
}

func getPersonaDetails(personaName string) (*Persona, error) {
	apiURL := getAPIURL()
	resp, err := http.Get(fmt.Sprintf("%s/api/persona/%s", apiURL, personaName))
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	var persona Persona
	if err := json.NewDecoder(resp.Body).Decode(&persona); err != nil {
		return nil, err
	}

	return &persona, nil
}

func trainPersona(personaName string, payload map[string]interface{}) (string, error) {
	apiURL := getAPIURL()
	
	jsonData, err := json.Marshal(payload)
	if err != nil {
		return "", err
	}

	resp, err := http.Post(
		fmt.Sprintf("%s/api/persona/%s/train", apiURL, personaName),
		"application/json",
		strings.NewReader(string(jsonData)),
	)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	var result map[string]interface{}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return "", err
	}

	resultJSON, _ := json.MarshalIndent(result, "", "  ")
	return string(resultJSON), nil
}

func activatePersona(personaName string) (string, error) {
	apiURL := getAPIURL()
	
	resp, err := http.Post(
		fmt.Sprintf("%s/api/persona/%s/activate", apiURL, personaName),
		"application/json",
		nil,
	)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	var result map[string]interface{}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return "", err
	}

	resultJSON, _ := json.MarshalIndent(result, "", "  ")
	return string(resultJSON), nil
}

func deactivatePersona(personaName string) (string, error) {
	apiURL := getAPIURL()
	
	resp, err := http.Post(
		fmt.Sprintf("%s/api/persona/%s/deactivate", apiURL, personaName),
		"application/json",
		nil,
	)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	var result map[string]interface{}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return "", err
	}

	resultJSON, _ := json.MarshalIndent(result, "", "  ")
	return string(resultJSON), nil
}
