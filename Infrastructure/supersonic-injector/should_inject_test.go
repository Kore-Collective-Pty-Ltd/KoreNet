package main

import (
	"encoding/json"
	"testing"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

// Pure-function tests for shouldInjectSupersonic: cover both opt-out
// surfaces (documented deployment label + webhook-written pod-template
// annotation) and the keyword heuristic.

func TestShouldInjectSupersonic_DeploymentLabelTrueSkips(t *testing.T) {
	// Documented opt-out: users set supersonic-injected="true" as a
	// deployment-level label to disable injection
	// (Infrastructure/SUPERSONIC_AUTO_INJECTION.md, "Disabling
	// Auto-Injection → For specific deployment").
	if shouldInjectSupersonic(
		map[string]string{"supersonic-injected": "true"},
		nil,
		"bitcoin-validator",
	) {
		t.Fatal("expected skip when deployment label supersonic-injected=true is set")
	}
}

func TestShouldInjectSupersonic_DeploymentLabelFalseDoesNotSkip(t *testing.T) {
	if !shouldInjectSupersonic(
		map[string]string{"supersonic-injected": "false"},
		nil,
		"bitcoin-validator",
	) {
		t.Fatal("expected injection when deployment label value is not 'true'")
	}
}

func TestShouldInjectSupersonic_PodAnnotationTrueSkips(t *testing.T) {
	// Webhook self-idempotency: when we've already written the marker
	// to the pod template, don't re-render a patch on re-admission.
	if shouldInjectSupersonic(
		nil,
		map[string]string{"supersonic-injected": "true"},
		"bitcoin-validator",
	) {
		t.Fatal("expected skip when pod-template annotation supersonic-injected=true is set")
	}
}

func TestShouldInjectSupersonic_PodAnnotationFalseDoesNotSkip(t *testing.T) {
	if !shouldInjectSupersonic(
		nil,
		map[string]string{"supersonic-injected": "false"},
		"bitcoin-validator",
	) {
		t.Fatal("expected injection when pod-template annotation value is not 'true'")
	}
}

func TestShouldInjectSupersonic_NilBothBlockchainKeywordInjects(t *testing.T) {
	for _, name := range []string{"bitcoin-validator", "ethereum-node", "korechain-bridge", "bsc-validator"} {
		if !shouldInjectSupersonic(nil, nil, name) {
			t.Errorf("expected injection for keyword match %q with nil labels and annotations", name)
		}
	}
}

func TestShouldInjectSupersonic_NonBlockchainNameSkipped(t *testing.T) {
	for _, name := range []string{"frontend", "backend", "api", "worker"} {
		if shouldInjectSupersonic(nil, nil, name) {
			t.Errorf("expected skip for non-matching name %q", name)
		}
	}
}

// End-to-end tests through mutateDeployment confirming both opt-out
// surfaces short-circuit the webhook before any patch is emitted.

func TestMutateDeployment_DeploymentLabelSuppressesInjection(t *testing.T) {
	// Documented opt-out. A keyword-matching deployment that explicitly
	// opts out via the top-level label must not be mutated.
	d := &appsv1.Deployment{
		ObjectMeta: metav1.ObjectMeta{
			Name:   "bitcoin-validator",
			Labels: map[string]string{"supersonic-injected": "true"},
		},
		Spec: appsv1.DeploymentSpec{
			Template: corev1.PodTemplateSpec{
				Spec: corev1.PodSpec{
					Containers: []corev1.Container{{Name: "main"}},
				},
			},
		},
	}
	raw, err := json.Marshal(d)
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	ar := mustAdmissionReview(t, raw)

	resp := mutateDeployment(ar)
	if !resp.Allowed {
		t.Fatalf("expected Allowed=true, got %+v", resp)
	}
	if len(resp.Patch) != 0 {
		t.Errorf("expected no patch when deployment label opts out, got %s", string(resp.Patch))
	}
}

func TestMutateDeployment_PodTemplateAnnotationSuppressesInjection(t *testing.T) {
	// Self-idempotency: second pass through the webhook after the first
	// successful injection must emit no patch.
	d := &appsv1.Deployment{
		ObjectMeta: metav1.ObjectMeta{Name: "bitcoin-validator"},
		Spec: appsv1.DeploymentSpec{
			Template: corev1.PodTemplateSpec{
				ObjectMeta: metav1.ObjectMeta{
					Annotations: map[string]string{"supersonic-injected": "true"},
				},
				Spec: corev1.PodSpec{
					Containers: []corev1.Container{{Name: "main"}},
				},
			},
		},
	}
	raw, err := json.Marshal(d)
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	ar := mustAdmissionReview(t, raw)

	resp := mutateDeployment(ar)
	if !resp.Allowed {
		t.Fatalf("expected Allowed=true, got %+v", resp)
	}
	if len(resp.Patch) != 0 {
		t.Errorf("expected no patch when pod-template annotation already marks injected, got %s", string(resp.Patch))
	}
}
