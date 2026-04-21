package main

import (
	"encoding/json"
	"strings"
	"testing"

	jsonpatch "github.com/evanphx/json-patch/v5"
	appsv1 "k8s.io/api/apps/v1"
	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

// newDeployment builds a minimal Deployment with the given container env slices.
func newDeployment(name string, annotations map[string]string, envs ...[]corev1.EnvVar) *appsv1.Deployment {
	containers := make([]corev1.Container, 0, len(envs))
	for i, e := range envs {
		c := corev1.Container{Name: "c"}
		if i == 0 {
			c.Name = "main"
		}
		c.Env = e
		containers = append(containers, c)
	}
	return &appsv1.Deployment{
		ObjectMeta: metav1.ObjectMeta{Name: name},
		Spec: appsv1.DeploymentSpec{
			Template: corev1.PodTemplateSpec{
				ObjectMeta: metav1.ObjectMeta{Annotations: annotations},
				Spec:       corev1.PodSpec{Containers: containers},
			},
		},
	}
}

// applyPatch serialises the deployment, applies the RFC 6902 patch ops, and
// deserialises the result — mirroring what the API server does when it receives
// the webhook response.
func applyPatch(t *testing.T, d *appsv1.Deployment, ops []jsonPatchOp) *appsv1.Deployment {
	t.Helper()

	original, err := json.Marshal(d)
	if err != nil {
		t.Fatalf("marshal deployment: %v", err)
	}
	patchBytes, err := json.Marshal(ops)
	if err != nil {
		t.Fatalf("marshal patch: %v", err)
	}
	patch, err := jsonpatch.DecodePatch(patchBytes)
	if err != nil {
		t.Fatalf("decode patch: %v (patch=%s)", err, string(patchBytes))
	}
	mutated, err := patch.Apply(original)
	if err != nil {
		t.Fatalf("apply patch: %v (patch=%s)", err, string(patchBytes))
	}
	var out appsv1.Deployment
	if err := json.Unmarshal(mutated, &out); err != nil {
		t.Fatalf("unmarshal mutated: %v", err)
	}
	return &out
}

func assertHasSupersonic(t *testing.T, c corev1.Container) {
	t.Helper()
	want := map[string]string{}
	for _, env := range supersonicEnvVars {
		want[env.Name] = env.Value
	}
	got := map[string]string{}
	for _, env := range c.Env {
		got[env.Name] = env.Value
	}
	for name, wantVal := range want {
		if gotVal, ok := got[name]; !ok || gotVal != wantVal {
			t.Errorf("container %q missing or incorrect env %q: got %q, want %q", c.Name, name, gotVal, wantVal)
		}
	}
}

func TestBuildSupersonicPatch_ContainerWithoutEnv(t *testing.T) {
	d := newDeployment("bitcoin-validator", nil, nil)

	ops := buildSupersonicPatch(d)
	if len(ops) == 0 {
		t.Fatal("expected patch ops, got none")
	}

	mutated := applyPatch(t, d, ops)
	if len(mutated.Spec.Template.Spec.Containers) != 1 {
		t.Fatalf("expected 1 container, got %d", len(mutated.Spec.Template.Spec.Containers))
	}
	assertHasSupersonic(t, mutated.Spec.Template.Spec.Containers[0])

	if got := mutated.Spec.Template.Annotations["supersonic-injected"]; got != "true" {
		t.Errorf("expected annotation supersonic-injected=true, got %q", got)
	}
}

func TestBuildSupersonicPatch_ContainerWithExistingEnv(t *testing.T) {
	existing := []corev1.EnvVar{
		{Name: "EXISTING", Value: "value"},
		{Name: "ANOTHER", Value: "x"},
	}
	d := newDeployment("ethereum-node", map[string]string{"team": "blockchain"}, existing)

	ops := buildSupersonicPatch(d)
	mutated := applyPatch(t, d, ops)

	c := mutated.Spec.Template.Spec.Containers[0]
	// Existing env must still be present, in order, at the front.
	if len(c.Env) < len(existing) {
		t.Fatalf("existing env clobbered: got %d entries, expected at least %d", len(c.Env), len(existing))
	}
	for i, want := range existing {
		if c.Env[i].Name != want.Name || c.Env[i].Value != want.Value {
			t.Errorf("existing env[%d] = %v, want %v", i, c.Env[i], want)
		}
	}
	assertHasSupersonic(t, c)

	if got := mutated.Spec.Template.Annotations["team"]; got != "blockchain" {
		t.Errorf("pre-existing annotation clobbered: got team=%q", got)
	}
	if got := mutated.Spec.Template.Annotations["supersonic-injected"]; got != "true" {
		t.Errorf("expected supersonic-injected=true, got %q", got)
	}
}

func TestBuildSupersonicPatch_MultipleContainersMixed(t *testing.T) {
	d := newDeployment(
		"korechain-bridge",
		nil,
		[]corev1.EnvVar{{Name: "FOO", Value: "bar"}}, // existing env
		nil, // no env
	)

	ops := buildSupersonicPatch(d)
	mutated := applyPatch(t, d, ops)

	if got := len(mutated.Spec.Template.Spec.Containers); got != 2 {
		t.Fatalf("expected 2 containers, got %d", got)
	}
	assertHasSupersonic(t, mutated.Spec.Template.Spec.Containers[0])
	assertHasSupersonic(t, mutated.Spec.Template.Spec.Containers[1])

	if mutated.Spec.Template.Spec.Containers[0].Env[0].Name != "FOO" {
		t.Errorf("expected FOO to remain at index 0 of first container's env, got %q",
			mutated.Spec.Template.Spec.Containers[0].Env[0].Name)
	}
}

func TestBuildSupersonicPatch_PartiallyInjectedMultiContainer(t *testing.T) {
	// One container already has SUPERSONIC_ENABLED, the other does not.
	// The webhook must still inject into the second container.
	d := newDeployment(
		"korechain-bridge",
		map[string]string{"supersonic-injected": "true"},
		append([]corev1.EnvVar{{Name: "SUPERSONIC_ENABLED", Value: "true"}}, supersonicEnvVars[1:]...),
		[]corev1.EnvVar{{Name: "FOO", Value: "bar"}}, // needs injection
	)

	ops := buildSupersonicPatch(d)
	if len(ops) == 0 {
		t.Fatal("expected patch ops for partially-injected deployment, got none")
	}

	mutated := applyPatch(t, d, ops)
	if got := len(mutated.Spec.Template.Spec.Containers); got != 2 {
		t.Fatalf("expected 2 containers, got %d", got)
	}
	assertHasSupersonic(t, mutated.Spec.Template.Spec.Containers[1])

	// First container should be unchanged.
	if mutated.Spec.Template.Spec.Containers[0].Env[0].Name != "SUPERSONIC_ENABLED" {
		t.Errorf("first container env was modified unexpectedly")
	}
}

func TestBuildSupersonicPatch_AlreadyInjectedContainerSkipped(t *testing.T) {
	d := newDeployment(
		"tron-validator",
		map[string]string{"supersonic-injected": "true"},
		append([]corev1.EnvVar{{Name: "SUPERSONIC_ENABLED", Value: "true"}}, corev1.EnvVar{Name: "KEEP", Value: "1"}),
	)

	ops := buildSupersonicPatch(d)
	if len(ops) != 0 {
		t.Errorf("expected no ops for already-injected deployment, got %d: %+v", len(ops), ops)
	}
}

func TestBuildSupersonicPatch_EmitsAddNotReplaceForMissingAnnotations(t *testing.T) {
	// When annotations map is nil, we must use a single add with a full map
	// value — emitting an op with path `.../annotations/<key>` against a
	// missing parent fails per RFC 6902 §4.1.
	d := newDeployment("polygon-node", nil, nil)
	ops := buildSupersonicPatch(d)

	var annotationOps []jsonPatchOp
	for _, op := range ops {
		if strings.HasPrefix(op.Path, "/spec/template/metadata/annotations") {
			annotationOps = append(annotationOps, op)
		}
	}
	if len(annotationOps) != 1 {
		t.Fatalf("expected exactly 1 annotation op, got %d: %+v", len(annotationOps), annotationOps)
	}
	if annotationOps[0].Path != "/spec/template/metadata/annotations" {
		t.Errorf("expected single add to annotations map, got path %q", annotationOps[0].Path)
	}
}

func TestMutateDeployment_EmitsValidJSONPatchBytes(t *testing.T) {
	// End-to-end: raw AdmissionReview → AdmissionResponse.Patch is a valid
	// RFC 6902 document that parses and applies cleanly.
	d := newDeployment("bsc-bridge", nil, nil)
	raw, err := json.Marshal(d)
	if err != nil {
		t.Fatalf("marshal: %v", err)
	}
	ar := mustAdmissionReview(t, raw)

	resp := mutateDeployment(ar)
	if !resp.Allowed {
		t.Fatalf("expected Allowed=true, got %+v", resp)
	}
	if resp.PatchType == nil || *resp.PatchType != "JSONPatch" {
		t.Fatalf("expected PatchType=JSONPatch, got %v", resp.PatchType)
	}
	patch, err := jsonpatch.DecodePatch(resp.Patch)
	if err != nil {
		t.Fatalf("response patch did not parse as RFC 6902: %v (patch=%s)", err, string(resp.Patch))
	}
	mutated, err := patch.Apply(raw)
	if err != nil {
		t.Fatalf("response patch failed to apply: %v", err)
	}
	var out appsv1.Deployment
	if err := json.Unmarshal(mutated, &out); err != nil {
		t.Fatalf("unmarshal mutated: %v", err)
	}
	assertHasSupersonic(t, out.Spec.Template.Spec.Containers[0])
}

func TestMutateDeployment_PartiallyInjectedMultiContainer(t *testing.T) {
	// Regression: the old hasSupersonicEnv early-out would skip the entire
	// deployment if ANY container already had SUPERSONIC_ENABLED, leaving
	// the other containers un-injected.
	d := newDeployment(
		"korechain-bridge",
		nil,
		append([]corev1.EnvVar{{Name: "SUPERSONIC_ENABLED", Value: "true"}}, supersonicEnvVars[1:]...),
		[]corev1.EnvVar{{Name: "APP", Value: "sidecar"}}, // needs injection
	)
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
		t.Fatal("expected patch for partially-injected deployment, got none")
	}

	patch, err := jsonpatch.DecodePatch(resp.Patch)
	if err != nil {
		t.Fatalf("decode patch: %v", err)
	}
	mutated, err := patch.Apply(raw)
	if err != nil {
		t.Fatalf("apply patch: %v", err)
	}
	var out appsv1.Deployment
	if err := json.Unmarshal(mutated, &out); err != nil {
		t.Fatalf("unmarshal: %v", err)
	}
	assertHasSupersonic(t, out.Spec.Template.Spec.Containers[1])
}

func TestMutateDeployment_SkipsNonBlockchainNames(t *testing.T) {
	d := newDeployment("frontend", nil, nil)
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
		t.Errorf("expected no patch for non-blockchain deployment, got %s", string(resp.Patch))
	}
}
