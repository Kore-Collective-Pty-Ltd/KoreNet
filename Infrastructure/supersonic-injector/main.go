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

// shouldInjectSupersonic reports whether the admission webhook should
// attempt injection for a deployment. It returns false when any of
// the following is true:
//
//  1. The deployment carries the documented opt-out label
//     `supersonic-injected: "true"` on its top-level metadata. This is
//     the user-facing mechanism described in
//     Infrastructure/SUPERSONIC_AUTO_INJECTION.md ("Disabling
//     Auto-Injection → For specific deployment") and must be honoured.
//  2. The pod template already carries the `supersonic-injected=true`
//     annotation. This is the idempotency marker this webhook writes
//     itself on every successful injection (see buildSupersonicPatch)
//     and prevents the webhook from re-rendering a patch on every
//     reconciliation.
//  3. The deployment name does not match any of the blockchain-service
//     keyword heuristics.
//
// Historically the webhook only consulted (1) but wrote its marker to
// the pod-template annotations in (2), so the self-idempotency guard
// was dead code. This function intentionally checks both: labels for
// the documented user opt-out, annotations for the webhook's own
// idempotency marker.
func shouldInjectSupersonic(labels, annotations map[string]string, name string) bool {
	if labels != nil {
		if val, ok := labels["supersonic-injected"]; ok && val == "true" {
			return false
		}
	}
	if annotations != nil {
		if val, ok := annotations["supersonic-injected"]; ok && val == "true" {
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

// jsonPatchOp is a single RFC 6902 JSON Patch operation. The admission
// webhook returns these (marshaled as a JSON array) when PatchType is
// set to admissionv1.PatchTypeJSONPatch.
type jsonPatchOp struct {
	Op    string      `json:"op"`
	Path  string      `json:"path"`
	Value interface{} `json:"value,omitempty"`
}

// containerHasSupersonicEnv reports whether the given container already
// has the SUPERSONIC_ENABLED env var (our idempotency marker).
func containerHasSupersonicEnv(c corev1.Container) bool {
	for _, env := range c.Env {
		if env.Name == "SUPERSONIC_ENABLED" {
			return true
		}
	}
	return false
}

// buildSupersonicPatch returns the RFC 6902 operations required to
// inject SUPERSONIC_* env vars into every container that doesn't already
// have them, plus the `supersonic-injected=true` pod-template annotation.
// Returns an empty slice if nothing needs changing.
func buildSupersonicPatch(deployment *appsv1.Deployment) []jsonPatchOp {
	var ops []jsonPatchOp

	containers := deployment.Spec.Template.Spec.Containers
	for i, c := range containers {
		if containerHasSupersonicEnv(c) {
			continue
		}
		if len(c.Env) == 0 {
			// Container has no env slice at all — add it wholesale.
			ops = append(ops, jsonPatchOp{
				Op:    "add",
				Path:  fmt.Sprintf("/spec/template/spec/containers/%d/env", i),
				Value: supersonicEnvVars,
			})
			continue
		}
		// Append each supersonic env var to the existing slice.
		for _, env := range supersonicEnvVars {
			ops = append(ops, jsonPatchOp{
				Op:    "add",
				Path:  fmt.Sprintf("/spec/template/spec/containers/%d/env/-", i),
				Value: env,
			})
		}
	}

	// Mark the pod template as injected (idempotency for future
	// admission reviews and visibility for operators). If the
	// annotations map doesn't exist yet, create it in a single op.
	if deployment.Spec.Template.Annotations == nil {
		ops = append(ops, jsonPatchOp{
			Op:   "add",
			Path: "/spec/template/metadata/annotations",
			Value: map[string]string{
				"supersonic-injected": "true",
			},
		})
	} else if deployment.Spec.Template.Annotations["supersonic-injected"] != "true" {
		ops = append(ops, jsonPatchOp{
			Op:    "add",
			Path:  "/spec/template/metadata/annotations/supersonic-injected",
			Value: "true",
		})
	}

	return ops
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

	if !shouldInjectSupersonic(deployment.Labels, deployment.Spec.Template.Annotations, deployment.Name) {
		log.Printf("Skipping injection for %s (not a blockchain service)", deployment.Name)
		return &admissionv1.AdmissionResponse{
			Allowed: true,
		}
	}

	patch := buildSupersonicPatch(&deployment)
	if len(patch) == 0 {
		// Nothing to change — allow without a patch.
		return &admissionv1.AdmissionResponse{Allowed: true}
	}

	patchBytes, err := json.Marshal(patch)
	if err != nil {
		log.Printf("Could not marshal JSON patch: %v", err)
		return &admissionv1.AdmissionResponse{
			Result: &metav1.Status{
				Message: err.Error(),
			},
		}
	}

	log.Printf("Injecting Supersonic into %s (%d patch op(s))", deployment.Name, len(patch))

	pt := admissionv1.PatchTypeJSONPatch
	return &admissionv1.AdmissionResponse{
		Allowed:   true,
		Patch:     patchBytes,
		PatchType: &pt,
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
