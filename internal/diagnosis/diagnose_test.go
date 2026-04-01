package diagnosis

import (
	"context"
	"testing"

	corev1 "k8s.io/api/core/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/client-go/kubernetes/fake"
)

func TestDiagnoseAndRepair_NilClient(t *testing.T) {
	engine := NewDiagnosisEngine() // nil client

	result, err := engine.DiagnoseAndRepair(context.Background(), []string{"kore-api"}, 0)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if result.IncidentCount != 0 {
		t.Errorf("expected 0 incidents, got %d", result.IncidentCount)
	}
	if result.TotalRepairs != 0 {
		t.Errorf("expected 0 repairs, got %d", result.TotalRepairs)
	}
	// Parallelism should default to DefaultParallelDiagnose when 0 is passed.
	if result.Parallelism != DefaultParallelDiagnose {
		t.Errorf("expected parallelism=%d, got %d", DefaultParallelDiagnose, result.Parallelism)
	}
}

func TestDiagnoseAndRepair_DefaultParallelism(t *testing.T) {
	if DefaultParallelDiagnose != 40 {
		t.Errorf("DefaultParallelDiagnose should be 40, got %d", DefaultParallelDiagnose)
	}
}

func TestDiagnoseAndRepair_NoIncidents(t *testing.T) {
	// A running pod with no waiting containers should produce no incidents.
	pod := makePod("kore-api", "healthy-1", corev1.PodRunning, "", 0)
	client := fake.NewSimpleClientset(&pod)
	engine := NewDiagnosisEngineWithClient(client)

	result, err := engine.DiagnoseAndRepair(context.Background(), []string{"kore-api"}, 40)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if result.IncidentCount != 0 {
		t.Errorf("expected 0 incidents, got %d", result.IncidentCount)
	}
	if result.TotalRepairs != 0 {
		t.Errorf("expected 0 repairs, got %d", result.TotalRepairs)
	}
	if result.Parallelism != 40 {
		t.Errorf("expected parallelism=40, got %d", result.Parallelism)
	}
}

func TestDiagnoseAndRepair_WithIncidents(t *testing.T) {
	pods := []corev1.Pod{
		makePod("kore-api", "crash-1", corev1.PodRunning, "CrashLoopBackOff", 5),
		makePod("kore-api", "crash-2", corev1.PodRunning, "CrashLoopBackOff", 3),
		makePod("kore-api", "pull-1", corev1.PodPending, "ImagePullBackOff", 0),
		makePod("kore-api", "ok-1", corev1.PodRunning, "", 0),
	}
	objs := make([]runtime.Object, len(pods))
	for i := range pods {
		p := pods[i]
		objs[i] = &p
	}
	client := fake.NewSimpleClientset(objs...)
	engine := NewDiagnosisEngineWithClient(client)

	result, err := engine.DiagnoseAndRepair(context.Background(), []string{"kore-api"}, 40)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	// 3 unhealthy pods → 3 incidents.
	if result.IncidentCount != 3 {
		t.Errorf("expected 3 incidents, got %d", result.IncidentCount)
	}

	// 2 crash repairs + 1 image-pull repair = 3 total.
	if len(result.CrashRepairs) != 2 {
		t.Errorf("expected 2 crash repairs, got %d", len(result.CrashRepairs))
	}
	if len(result.ImagePullRepairs) != 1 {
		t.Errorf("expected 1 image pull repair, got %d", len(result.ImagePullRepairs))
	}
	if result.TotalRepairs != 3 {
		t.Errorf("expected TotalRepairs=3, got %d", result.TotalRepairs)
	}
	if result.Parallelism != 40 {
		t.Errorf("expected parallelism=40, got %d", result.Parallelism)
	}
}

func TestDiagnoseAndRepair_ZeroParallelismDefaultsTo40(t *testing.T) {
	client := fake.NewSimpleClientset()
	engine := NewDiagnosisEngineWithClient(client)

	result, err := engine.DiagnoseAndRepair(context.Background(), []string{"kore-api"}, 0)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if result.Parallelism != DefaultParallelDiagnose {
		t.Errorf("expected parallelism=%d when 0 passed, got %d", DefaultParallelDiagnose, result.Parallelism)
	}
}
