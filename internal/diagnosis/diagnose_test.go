package diagnosis

import (
	"context"
	"testing"

	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/client-go/kubernetes/fake"
)

// makePendingPod builds a pod in Pending phase with an optional scheduling failure condition.
func makePendingPod(ns, name, scheduledFailReason string) corev1.Pod {
	pod := corev1.Pod{
		ObjectMeta: metav1.ObjectMeta{
			Name:      name,
			Namespace: ns,
		},
		Spec: corev1.PodSpec{
			Containers: []corev1.Container{{Name: "app"}},
		},
		Status: corev1.PodStatus{
			Phase: corev1.PodPending,
		},
	}
	if scheduledFailReason != "" {
		pod.Status.Conditions = []corev1.PodCondition{
			{
				Type:    corev1.PodScheduled,
				Status:  corev1.ConditionFalse,
				Reason:  scheduledFailReason,
				Message: "0/3 nodes are available: 3 Insufficient memory.",
			},
		}
	}
	return pod
}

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

	// 2 crash + 1 image-pull = 3 incidents; ok-1 → no incident.
	if result.IncidentCount != 3 {
		t.Errorf("expected 3 incidents, got %d", result.IncidentCount)
	}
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

// ─── Pending pod detection ────────────────────────────────────────────────────

func TestPodToIncident_PendingNoCondition(t *testing.T) {
	// A Pending pod with no scheduling condition should produce a BucketPending incident.
	pod := makePendingPod("kore-api", "unscheduled-1", "")
	inc, ok := podToIncident(pod)
	if !ok {
		t.Fatal("expected incident for Pending pod, got none")
	}
	if inc.Bucket != BucketPending {
		t.Errorf("expected bucket=%s, got %s", BucketPending, inc.Bucket)
	}
	if inc.Severity != SeverityMedium {
		t.Errorf("expected severity=%s, got %s", SeverityMedium, inc.Severity)
	}
	if inc.Namespace != "kore-api" {
		t.Errorf("expected namespace=kore-api, got %s", inc.Namespace)
	}
}

func TestPodToIncident_PendingWithScheduleFailure(t *testing.T) {
	pod := makePendingPod("kube-system", "coredns-abc", "Unschedulable")
	inc, ok := podToIncident(pod)
	if !ok {
		t.Fatal("expected incident for Pending pod, got none")
	}
	if inc.Bucket != BucketPending {
		t.Errorf("expected bucket=%s, got %s", BucketPending, inc.Bucket)
	}
	if len(inc.Symptoms) == 0 || inc.Symptoms[0] != "Unschedulable" {
		t.Errorf("expected symptom Unschedulable, got %v", inc.Symptoms)
	}
	if len(inc.Evidence.Events) == 0 {
		t.Errorf("expected scheduling failure message in events, got none")
	}
	if len(inc.RecommendedActions) == 0 {
		t.Errorf("expected recommended actions for Pending pod, got none")
	}
}

func TestPodToIncident_CrashLoopTakesPriorityOverPending(t *testing.T) {
	// A pod in Pending phase but with a CrashLoopBackOff container status
	// should be classified as CrashLoopBackOff, not Pending.
	pod := makePod("kore-api", "crash-pending", corev1.PodPending, "CrashLoopBackOff", 3)
	inc, ok := podToIncident(pod)
	if !ok {
		t.Fatal("expected incident, got none")
	}
	if inc.Bucket != BucketCrashLoop {
		t.Errorf("expected bucket=%s, got %s", BucketCrashLoop, inc.Bucket)
	}
}

func TestPodToIncident_RunningNoIssues(t *testing.T) {
	pod := makePod("kore-api", "ok-pod", corev1.PodRunning, "", 0)
	_, ok := podToIncident(pod)
	if ok {
		t.Error("expected no incident for healthy Running pod")
	}
}

// ─── All-namespaces scanning ──────────────────────────────────────────────────

func TestScanWorkloads_AllNamespaces(t *testing.T) {
	// Pods in different namespaces; passing nil should find incidents across all of them.
	pods := []corev1.Pod{
		makePod("kore-api", "crash-1", corev1.PodRunning, "CrashLoopBackOff", 5),
		makePod("kore-fabric", "pull-1", corev1.PodPending, "ImagePullBackOff", 0),
		makePendingPod("kube-system", "coredns-1", "Unschedulable"),
	}
	objs := make([]runtime.Object, len(pods))
	for i := range pods {
		p := pods[i]
		objs[i] = &p
	}
	client := fake.NewSimpleClientset(objs...)
	engine := NewDiagnosisEngineWithClient(client)

	// nil → all namespaces
	incidents, err := engine.ScanWorkloads(context.Background(), nil)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if len(incidents) != 3 {
		t.Errorf("expected 3 incidents across all namespaces, got %d", len(incidents))
	}
}

func TestScanWorkloads_SpecificNamespace(t *testing.T) {
	pods := []corev1.Pod{
		makePod("kore-api", "crash-1", corev1.PodRunning, "CrashLoopBackOff", 5),
		makePod("kore-fabric", "pull-1", corev1.PodPending, "ImagePullBackOff", 0),
	}
	objs := make([]runtime.Object, len(pods))
	for i := range pods {
		p := pods[i]
		objs[i] = &p
	}
	client := fake.NewSimpleClientset(objs...)
	engine := NewDiagnosisEngineWithClient(client)

	incidents, err := engine.ScanWorkloads(context.Background(), []string{"kore-api"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if len(incidents) != 1 {
		t.Errorf("expected 1 incident from kore-api only, got %d", len(incidents))
	}
	if incidents[0].Namespace != "kore-api" {
		t.Errorf("expected namespace=kore-api, got %s", incidents[0].Namespace)
	}
}

// ─── PendingCount in DiagnoseResult ──────────────────────────────────────────

func TestDiagnoseAndRepair_PendingCount(t *testing.T) {
	pods := []corev1.Pod{
		makePod("kore-api", "crash-1", corev1.PodRunning, "CrashLoopBackOff", 5),
		makePendingPod("kore-api", "pending-1", "Unschedulable"),
		makePendingPod("kore-api", "pending-2", ""),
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

	// 1 crash + 2 pending = 3 incidents total.
	if result.IncidentCount != 3 {
		t.Errorf("expected 3 incidents, got %d", result.IncidentCount)
	}
	if result.PendingCount != 2 {
		t.Errorf("expected PendingCount=2, got %d", result.PendingCount)
	}
	// Pending pods are not repaired.
	if result.TotalRepairs != 1 {
		t.Errorf("expected TotalRepairs=1 (only the crash pod), got %d", result.TotalRepairs)
	}
}
