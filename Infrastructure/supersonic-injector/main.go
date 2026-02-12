package main

import (
	"encoding/json"
	"fmt"
	"io/ioutil"
	"log"
	"net/http"
	"os"
	"strings"

	admissionv1 "k8s.io/api/admission/v1"
	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/runtime/serializer"
)

var (
	runtimeScheme = runtime.NewScheme()
	codecs        = serializer.NewCodecFactory(runtimeScheme)
	deserializer  = codecs.UniversalDeserializer()
)

var supersonicEnvVars = []corev1.EnvVar{
	{Name: "SUPERSONIC_ENABLED", Value: "true"},
	{Name: "SUPERSONIC_PARALLEL_PROCESSING", Value: "true"},
	{Name: "SUPERSONIC_BATCH_SIZE", Value: "1000"},
	{Name: "SUPERSONIC_CACHE_ENABLED", Value: "true"},
	{Name: "SUPERSONIC_COMPRESSION", Value: "true"},
	{Name: "SUPERSONIC_ASYNC_OPERATIONS", Value: "true"},
	{Name: "SUPERSONIC_PARALLEL_DOWNLOADS", Value: "8"},
	{Name: "SUPERSONIC_PARALLEL_VALIDATIONS", Value: "16"},
}

func init() {
	_ = corev1.AddToScheme(runtimeScheme)
	_ = appsv1.AddToScheme(runtimeScheme)
	_ = admissionv1.AddToScheme(runtimeScheme)
}

func shouldInjectSupersonic(labels map[string]string, name string) bool {
	if labels != nil {
		if val, ok := labels["supersonic-injected"]; ok && val == "true" {
			return false
		}
	}

	nameLower := strings.ToLower(name)
	keywords := []string{
		"validator", "bridge", "bitcoin", "ethereum", "blockchain",
		"node", "tron", "bsc", "polygon", "avalanche", "arbitrum",
		"korechain", "atomic", "flash", "swap", "koresafe", "vale",
	}

	for _, keyword := range keywords {
		if strings.Contains(nameLower, keyword) {
			return true
		}
	}

	return false
}

func hasSupersonicEnv(containers []corev1.Container) bool {
	for _, container := range containers {
		for _, env := range container.Env {
			if env.Name == "SUPERSONIC_ENABLED" {
				return true
			}
		}
	}
	return false
}

func injectSupersonicEnv(containers []corev1.Container) []corev1.Container {
	for i := range containers {
		if !hasSupersonicEnv([]corev1.Container{containers[i]}) {
			containers[i].Env = append(containers[i].Env, supersonicEnvVars...)
		}
	}
	return containers
}

func mutateDeployment(ar *admissionv1.AdmissionReview) *admissionv1.AdmissionResponse {
	req := ar.Request
	var deployment appsv1.Deployment

	if err := json.Unmarshal(req.Object.Raw, &deployment); err != nil {
		log.Printf("Could not unmarshal deployment: %v", err)
		return &admissionv1.AdmissionResponse{
			Result: &metav1.Status{
				Message: err.Error(),
			},
		}
	}

	log.Printf("Reviewing deployment: %s/%s", deployment.Namespace, deployment.Name)

	if !shouldInjectSupersonic(deployment.Labels, deployment.Name) {
		log.Printf("Skipping injection for %s (not a blockchain service)", deployment.Name)
		return &admissionv1.AdmissionResponse{
			Allowed: true,
		}
	}

	if hasSupersonicEnv(deployment.Spec.Template.Spec.Containers) {
		log.Printf("Skipping injection for %s (already has Supersonic)", deployment.Name)
		return &admissionv1.AdmissionResponse{
			Allowed: true,
		}
	}

	log.Printf("Injecting Supersonic into %s", deployment.Name)
	deployment.Spec.Template.Spec.Containers = injectSupersonicEnv(deployment.Spec.Template.Spec.Containers)

	if deployment.Spec.Template.Annotations == nil {
		deployment.Spec.Template.Annotations = make(map[string]string)
	}
	deployment.Spec.Template.Annotations["supersonic-injected"] = "true"

	marshaledDeployment, err := json.Marshal(deployment)
	if err != nil {
		log.Printf("Could not marshal deployment: %v", err)
		return &admissionv1.AdmissionResponse{
			Result: &metav1.Status{
				Message: err.Error(),
			},
		}
	}

	return &admissionv1.AdmissionResponse{
		Allowed: true,
		Patch:   marshaledDeployment,
		PatchType: func() *admissionv1.PatchType {
			pt := admissionv1.PatchTypeJSONPatch
			return &pt
		}(),
	}
}

func mutateHandler(w http.ResponseWriter, r *http.Request) {
	body, err := ioutil.ReadAll(r.Body)
	if err != nil {
		log.Printf("Could not read request body: %v", err)
		http.Error(w, "could not read request body", http.StatusBadRequest)
		return
	}

	var admissionReview admissionv1.AdmissionReview
	if _, _, err := deserializer.Decode(body, nil, &admissionReview); err != nil {
		log.Printf("Could not decode admission review: %v", err)
		http.Error(w, "could not decode admission review", http.StatusBadRequest)
		return
	}

	admissionResponse := mutateDeployment(&admissionReview)
	admissionReview.Response = admissionResponse
	admissionReview.Response.UID = admissionReview.Request.UID

	resp, err := json.Marshal(admissionReview)
	if err != nil {
		log.Printf("Could not marshal response: %v", err)
		http.Error(w, "could not marshal response", http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	w.Write(resp)
}

func healthHandler(w http.ResponseWriter, r *http.Request) {
	w.WriteHeader(http.StatusOK)
	w.Write([]byte("OK"))
}

func main() {
	certFile := os.Getenv("TLS_CERT_FILE")
	keyFile := os.Getenv("TLS_KEY_FILE")

	if certFile == "" || keyFile == "" {
		log.Fatal("TLS_CERT_FILE and TLS_KEY_FILE must be set")
	}

	http.HandleFunc("/mutate", mutateHandler)
	http.HandleFunc("/health", healthHandler)

	log.Println("Starting Supersonic injector webhook server on :8443")
	if err := http.ListenAndServeTLS(":8443", certFile, keyFile, nil); err != nil {
		log.Fatalf("Failed to start server: %v", err)
	}
}
