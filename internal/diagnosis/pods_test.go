package diagnosis

import (
	"context"
	"testing"
	"time"

	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/client-go/kubernetes/fake"
)

// makePod is a test helper that builds a minimal corev1.Pod.
func makePod(ns, name string, phase corev1.PodPhase, waitingReason string, restarts int32) corev1.Pod {
	pod := corev1.Pod{
		ObjectMeta: metav1.ObjectMeta{
			Name:              name,
			Namespace:         ns,
			CreationTimestamp: metav1.NewTime(time.Now().Add(-5 * time.Minute)),
		},
		Spec: corev1.PodSpec{
			Containers: []corev1.Container{{Name: "app"}},
		},
		Status: corev1.PodStatus{
			Phase: phase,
			ContainerStatuses: []corev1.ContainerStatus{
				{
					Name:         "app",
					Ready:        waitingReason == "",
					RestartCount: restarts,
				},
			},
		},
	}
	if waitingReason != "" {
		pod.Status.ContainerStatuses[0].State = corev1.ContainerState{
			Waiting: &corev1.ContainerStateWaiting{Reason: waitingReason},
		}
	}
	return pod
}

func TestListPods_Empty(t *testing.T) {
	client := fake.NewSimpleClientset()
	engine := NewDiagnosisEngineWithClient(client)

	summary, err := engine.ListPods(context.Background(), []string{"default"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if summary.Total != 0 {
		t.Errorf("expected 0 pods, got %d", summary.Total)
	}
	if len(summary.Pods) != 0 {
		t.Errorf("expected empty pod list, got %d items", len(summary.Pods))
	}
}

func TestListPods_CountByStatus(t *testing.T) {
	pods := []corev1.Pod{
		makePod("kore-api", "api-1", corev1.PodRunning, "", 0),
		makePod("kore-api", "api-2", corev1.PodRunning, "", 1),
		makePod("kore-api", "api-3", corev1.PodPending, "CrashLoopBackOff", 5),
		makePod("kore-fabric", "fabric-1", corev1.PodRunning, "", 0),
		makePod("kore-fabric", "fabric-2", corev1.PodPending, "ImagePullBackOff", 0),
	}
	objs := make([]runtime.Object, len(pods))
	for i := range pods {
		p := pods[i]
		objs[i] = &p
	}
	client := fake.NewSimpleClientset(objs...)
	engine := NewDiagnosisEngineWithClient(client)

	summary, err := engine.ListPods(context.Background(), []string{"kore-api", "kore-fabric"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if summary.Total != 5 {
		t.Errorf("expected total=5, got %d", summary.Total)
	}

	// Phase counts
	if summary.CountByPhase["Running"] != 3 {
		t.Errorf("expected 3 Running pods, got %d", summary.CountByPhase["Running"])
	}
	if summary.CountByPhase["Pending"] != 2 {
		t.Errorf("expected 2 Pending pods, got %d", summary.CountByPhase["Pending"])
	}

	// Status counts
	if summary.CountByStatus["Running"] != 3 {
		t.Errorf("expected status Running=3, got %d", summary.CountByStatus["Running"])
	}
	if summary.CountByStatus["CrashLoopBackOff"] != 1 {
		t.Errorf("expected status CrashLoopBackOff=1, got %d", summary.CountByStatus["CrashLoopBackOff"])
	}
	if summary.CountByStatus["ImagePullBackOff"] != 1 {
		t.Errorf("expected status ImagePullBackOff=1, got %d", summary.CountByStatus["ImagePullBackOff"])
	}
}

func TestListPods_Fields(t *testing.T) {
	pod := makePod("kore-api", "api-pod", corev1.PodRunning, "", 3)
	client := fake.NewSimpleClientset(&pod)
	engine := NewDiagnosisEngineWithClient(client)

	summary, err := engine.ListPods(context.Background(), []string{"kore-api"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if summary.Total != 1 {
		t.Fatalf("expected 1 pod, got %d", summary.Total)
	}

	info := summary.Pods[0]
	if info.Name != "api-pod" {
		t.Errorf("expected name=api-pod, got %q", info.Name)
	}
	if info.Namespace != "kore-api" {
		t.Errorf("expected namespace=kore-api, got %q", info.Namespace)
	}
	if info.Phase != "Running" {
		t.Errorf("expected phase=Running, got %q", info.Phase)
	}
	if info.Status != "Running" {
		t.Errorf("expected status=Running, got %q", info.Status)
	}
	if info.Restarts != 3 {
		t.Errorf("expected restarts=3, got %d", info.Restarts)
	}
	if info.Ready != "1/1" {
		t.Errorf("expected ready=1/1, got %q", info.Ready)
	}
}

func TestListPods_NilClient(t *testing.T) {
	engine := NewDiagnosisEngine() // nil client

	summary, err := engine.ListPods(context.Background(), []string{"default"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if summary.Total != 0 {
		t.Errorf("expected 0 pods from nil client, got %d", summary.Total)
	}
}

func TestFormatAge(t *testing.T) {
	cases := []struct {
		d    time.Duration
		want string
	}{
		{30 * time.Second, "30s"},
		{5 * time.Minute, "5m"},
		{3 * time.Hour, "3h"},
		{2 * 24 * time.Hour, "2d"},
	}
	for _, tc := range cases {
		got := formatAge(time.Now().Add(-tc.d))
		if got != tc.want {
			t.Errorf("formatAge(-%v) = %q, want %q", tc.d, got, tc.want)
		}
	}
}
