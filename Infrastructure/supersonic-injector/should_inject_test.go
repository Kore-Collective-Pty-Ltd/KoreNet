package main

import (
	"encoding/json"
	"testing"

	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

func TestShouldInjectSupersonic_AnnotationTrueSkips(t *testing.T) {
	// Matches what the webhook actually writes on successful injection.
	if shouldInjectSupersonic(
		map[string]string{"supersonic-injected": "true"},
		"bitcoin-validator",
	) {
		t.Fatal("expected skip when pod-template annotation already marks injected")
	}
}

func TestShouldInjectSupersonic_AnnotationFalseDoesNotSkip(t *testing.T) {
	// A stray / explicit non-"true" value should not be treated as already-injected.
	if !shouldInjectSupersonic(
		map[string]string{"supersonic-injected": "false"},
		"bitcoin-validator",
	) {
		t.Fatal("expected injection when annotation value is not 'true'")
	}
}

func TestShouldInjectSupersonic_NilAnnotationsBlockchainKeyword(t *testing.T) {
	for _, name := range []string{"bitcoin-validator", "ethereum-node", "korechain-bridge", "bsc-validator"} {
		if !shouldInjectSupersonic(nil, name) {
			t.Errorf("expected injection for keyword match %q with nil annotations", name)
		}
	}
}

func TestShouldInjectSupersonic_NonBlockchainNameSkipped(t *testing.T) {
	for _, name := range []string{"frontend", "backend", "api", "worker"} {
		if shouldInjectSupersonic(nil, name) {
			t.Errorf("expected skip for non-matching name %q", name)
		}
	}
}

// Regression: the previous implementation consulted deployment.Labels
// for the "supersonic-injected" marker, but this webhook writes that
// marker to Spec.Template.Annotations — so a deployment label alone
// must not cause a keyword-matching deployment to be skipped.
func TestMutateDeployment_DeploymentLabelDoesNotSuppressInjection(t *testing.T) {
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
	if len(resp.Patch) == 0 {
		t.Fatal("expected a patch — deployment label must not suppress injection when the pod-template annotation is absent")
	}
}

// Positive idempotency case: when the pod-template annotation is
// already set, mutateDeployment must return Allowed=true with no patch.
func TestMutateDeployment_PodTemplateAnnotationSuppressesInjection(t *testing.T) {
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
