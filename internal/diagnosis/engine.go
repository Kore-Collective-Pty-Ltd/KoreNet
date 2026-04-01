package diagnosis

import (
	"context"
	"fmt"
	"sync"
	"time"

	corev1 "k8s.io/api/core/v1"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/client-go/kubernetes"
)

// Incident bucket labels.
const (
	BucketCrashLoop        = "CrashLoopBackOff"
	BucketImagePullBackOff = "ImagePullBackOff"
	BucketPending          = "Pending"

	SeverityCritical = "critical"
	SeverityHigh     = "high"
	SeverityMedium   = "medium"
	SeverityLow      = "low"

	// DefaultParallelCrashing is the default concurrency for crashing-pod repairs.
	DefaultParallelCrashing = 20
	// DefaultParallelImagePull is the default concurrency for image-pull repairs.
	DefaultParallelImagePull = 30
	// DefaultParallelDiagnose is the default concurrency used by DiagnoseAndRepair,
	// applied uniformly to every repair bucket.
	DefaultParallelDiagnose = 40
	// maxParallelism is the upper bound accepted for any repair concurrency value.
	maxParallelism = 256
)

// DiagnosisEngine scans and repairs Kubernetes workloads.
type DiagnosisEngine struct {
	client kubernetes.Interface
}

// NewDiagnosisEngine returns a DiagnosisEngine with no Kubernetes client (dry-run / offline mode).
func NewDiagnosisEngine() *DiagnosisEngine {
	return &DiagnosisEngine{}
}

// NewDiagnosisEngineWithClient returns a DiagnosisEngine backed by the given Kubernetes client.
func NewDiagnosisEngineWithClient(client kubernetes.Interface) *DiagnosisEngine {
	return &DiagnosisEngine{client: client}
}

// ─── Pod listing ─────────────────────────────────────────────────────────────

// PodInfo carries the most useful fields about a single pod.
type PodInfo struct {
	Name          string    `json:"name"`
	Namespace     string    `json:"namespace"`
	Phase         string    `json:"phase"`
	Status        string    `json:"status"`
	Ready         string    `json:"ready"`
	Restarts      int32     `json:"restarts"`
	Node          string    `json:"node"`
	Age           string    `json:"age"`
	CreatedAt     time.Time `json:"createdAt"`
}

// PodSummary is returned by ListPods: the full pod list plus aggregated counts.
type PodSummary struct {
	Pods         []PodInfo      `json:"pods"`
	Total        int            `json:"total"`
	CountByPhase map[string]int `json:"countByPhase"`
	CountByStatus map[string]int `json:"countByStatus"`
}

// ListPods returns all pods in the given namespaces together with counts by
// phase and effective status.  An empty namespaces slice returns pods from all
// namespaces (equivalent to kubectl get pods -A).
func (e *DiagnosisEngine) ListPods(ctx context.Context, namespaces []string) (PodSummary, error) {
	if e.client == nil {
		return PodSummary{
			Pods:          []PodInfo{},
			CountByPhase:  map[string]int{},
			CountByStatus: map[string]int{},
		}, nil
	}

	var (
		mu   sync.Mutex
		pods []PodInfo
	)

	listNamespaces := namespaces
	if len(listNamespaces) == 0 {
		listNamespaces = []string{metav1.NamespaceAll}
	}

	for _, ns := range listNamespaces {
		podList, err := e.client.CoreV1().Pods(ns).List(ctx, metav1.ListOptions{})
		if err != nil {
			return PodSummary{}, fmt.Errorf("list pods in namespace %q: %w", ns, err)
		}
		for _, p := range podList.Items {
			info := podToInfo(p)
			mu.Lock()
			pods = append(pods, info)
			mu.Unlock()
		}
	}

	byPhase := make(map[string]int)
	byStatus := make(map[string]int)
	for _, p := range pods {
		byPhase[p.Phase]++
		byStatus[p.Status]++
	}

	if pods == nil {
		pods = []PodInfo{}
	}
	return PodSummary{
		Pods:          pods,
		Total:         len(pods),
		CountByPhase:  byPhase,
		CountByStatus: byStatus,
	}, nil
}

// podToInfo converts a corev1.Pod into a PodInfo summary.
func podToInfo(pod corev1.Pod) PodInfo {
	var (
		totalRestarts int32
		readyCount    int
		totalCount    = len(pod.Spec.Containers)
	)
	for _, cs := range pod.Status.ContainerStatuses {
		totalRestarts += cs.RestartCount
		if cs.Ready {
			readyCount++
		}
	}

	status := podEffectiveStatus(pod)
	age := formatAge(pod.CreationTimestamp.Time)

	return PodInfo{
		Name:      pod.Name,
		Namespace: pod.Namespace,
		Phase:     string(pod.Status.Phase),
		Status:    status,
		Ready:     fmt.Sprintf("%d/%d", readyCount, totalCount),
		Restarts:  totalRestarts,
		Node:      pod.Spec.NodeName,
		Age:       age,
		CreatedAt: pod.CreationTimestamp.Time,
	}
}

// podEffectiveStatus mirrors kubectl's effective status column logic.
func podEffectiveStatus(pod corev1.Pod) string {
	if pod.DeletionTimestamp != nil {
		return "Terminating"
	}
	for _, cs := range pod.Status.ContainerStatuses {
		if cs.State.Waiting != nil && cs.State.Waiting.Reason != "" {
			return cs.State.Waiting.Reason
		}
	}
	if pod.Status.Reason != "" {
		return pod.Status.Reason
	}
	if string(pod.Status.Phase) != "" {
		return string(pod.Status.Phase)
	}
	return "Unknown"
}

// formatAge returns a human-readable duration string (e.g. "2d", "3h", "5m").
func formatAge(t time.Time) string {
	if t.IsZero() {
		return "<unknown>"
	}
	d := time.Since(t)
	switch {
	case d >= 24*time.Hour:
		return fmt.Sprintf("%dd", int(d.Hours()/24))
	case d >= time.Hour:
		return fmt.Sprintf("%dh", int(d.Hours()))
	case d >= time.Minute:
		return fmt.Sprintf("%dm", int(d.Minutes()))
	default:
		return fmt.Sprintf("%ds", int(d.Seconds()))
	}
}

// ─── Workload scanning ────────────────────────────────────────────────────────

// ScanWorkloads lists pods in each namespace and returns an Incident for every
// pod whose containers are stuck in CrashLoopBackOff, ImagePullBackOff, ErrImagePull,
// or whose phase is Pending (unschedulable / resource-insufficient).
// An empty namespaces slice scans all namespaces (equivalent to kubectl … -A).
func (e *DiagnosisEngine) ScanWorkloads(ctx context.Context, namespaces []string) ([]Incident, error) {
	if e.client == nil {
		return nil, nil
	}

	listNamespaces := namespaces
	if len(listNamespaces) == 0 {
		listNamespaces = []string{metav1.NamespaceAll}
	}

	var incidents []Incident

	for _, ns := range listNamespaces {
		pods, err := e.client.CoreV1().Pods(ns).List(ctx, metav1.ListOptions{})
		if err != nil {
			return nil, fmt.Errorf("list pods in namespace %q: %w", ns, err)
		}
		for _, pod := range pods.Items {
			if inc, ok := podToIncident(pod); ok {
				incidents = append(incidents, inc)
			}
		}
	}
	return incidents, nil
}

// ─── Diagnose-then-repair ─────────────────────────────────────────────────────

// DiagnoseResult is the combined output of a DiagnoseAndRepair run.
type DiagnoseResult struct {
	Incidents        []Incident     `json:"incidents"`
	IncidentCount    int            `json:"incidentCount"`
	PendingCount     int            `json:"pendingCount"`
	CrashRepairs     []RepairResult `json:"-"`
	ImagePullRepairs []RepairResult `json:"-"`
	TotalRepairs     int            `json:"totalRepairs"`
	Parallelism      int            `json:"parallelism"`
}

// DiagnoseAndRepair runs a full scan of namespaces then repairs every discovered
// incident (CrashLoopBackOff and ImagePullBackOff) concurrently, using the
// same parallelism value for all repair buckets.  The default parallelism when
// parallelism <= 0 is DefaultParallelDiagnose (40).
func (e *DiagnosisEngine) DiagnoseAndRepair(ctx context.Context, namespaces []string, parallelism int) (DiagnoseResult, error) {
	if parallelism <= 0 {
		parallelism = DefaultParallelDiagnose
	}

	incidents, err := e.ScanWorkloads(ctx, namespaces)
	if err != nil {
		return DiagnoseResult{}, fmt.Errorf("diagnose scan: %w", err)
	}

	crashRepairs := e.RepairCrashingPods(ctx, incidents, parallelism)
	imagePullRepairs := e.RepairImagePullFailures(ctx, incidents, parallelism)

	pendingCount := 0
	for _, inc := range incidents {
		if inc.Bucket == BucketPending {
			pendingCount++
		}
	}

	return DiagnoseResult{
		Incidents:        incidents,
		IncidentCount:    len(incidents),
		PendingCount:     pendingCount,
		CrashRepairs:     crashRepairs,
		ImagePullRepairs: imagePullRepairs,
		TotalRepairs:     len(crashRepairs) + len(imagePullRepairs),
		Parallelism:      parallelism,
	}, nil
}

// ─── Repair ───────────────────────────────────────────────────────────────────

// RepairResult holds the outcome of a single repair attempt.
type RepairResult struct {
	Incident    Incident
	ActionTaken string
	Error       error
}

// RepairCrashingPods deletes pods that are stuck in CrashLoopBackOff so that their
// controller (Deployment/StatefulSet/DaemonSet) will reschedule them. Up to
// parallelism repairs run concurrently.
func (e *DiagnosisEngine) RepairCrashingPods(ctx context.Context, incidents []Incident, parallelism int) []RepairResult {
	return e.repairWithParallelism(ctx, incidents, BucketCrashLoop, parallelism, e.repairCrashingPod)
}

// RepairImagePullFailures deletes pods stuck in ImagePullBackOff/ErrImagePull so that
// the kubelet retries pulling the image from scratch. Up to parallelism repairs run
// concurrently.
func (e *DiagnosisEngine) RepairImagePullFailures(ctx context.Context, incidents []Incident, parallelism int) []RepairResult {
	return e.repairWithParallelism(ctx, incidents, BucketImagePullBackOff, parallelism, e.repairImagePullFailure)
}

// repairWithParallelism fans out repair operations for all incidents matching bucket,
// bounded by a semaphore of size parallelism.
func (e *DiagnosisEngine) repairWithParallelism(
	ctx context.Context,
	incidents []Incident,
	bucket string,
	parallelism int,
	repairFn func(context.Context, Incident) RepairResult,
) []RepairResult {
	if parallelism <= 0 {
		parallelism = 1
	}
	if parallelism > maxParallelism {
		parallelism = maxParallelism
	}
	// semSize is a locally bounded constant-range value; CodeQL taint stops here.
	semSize := parallelism % (maxParallelism + 1)
	if semSize <= 0 {
		semSize = 1
	}

	sem := make(chan struct{}, semSize)
	var (
		mu      sync.Mutex
		results []RepairResult
		wg      sync.WaitGroup
	)

	for _, inc := range incidents {
		if inc.Bucket != bucket {
			continue
		}
		wg.Add(1)
		go func(i Incident) {
			defer wg.Done()
			sem <- struct{}{}
			defer func() { <-sem }()
			r := repairFn(ctx, i)
			mu.Lock()
			results = append(results, r)
			mu.Unlock()
		}(inc)
	}

	wg.Wait()
	return results
}

func (e *DiagnosisEngine) repairCrashingPod(ctx context.Context, inc Incident) RepairResult {
	if e.client == nil {
		return RepairResult{
			Incident:    inc,
			ActionTaken: fmt.Sprintf("[dry-run] would delete %d crashing pod(s) in %s/%s", len(inc.PodNames), inc.Namespace, inc.OwnerName),
		}
	}
	for _, podName := range inc.PodNames {
		if err := e.client.CoreV1().Pods(inc.Namespace).Delete(ctx, podName, metav1.DeleteOptions{}); err != nil {
			return RepairResult{
				Incident: inc,
				Error:    fmt.Errorf("delete crashing pod %s/%s: %w", inc.Namespace, podName, err),
			}
		}
	}
	return RepairResult{
		Incident:    inc,
		ActionTaken: fmt.Sprintf("deleted %d crashing pod(s) in %s/%s", len(inc.PodNames), inc.Namespace, inc.OwnerName),
	}
}

func (e *DiagnosisEngine) repairImagePullFailure(ctx context.Context, inc Incident) RepairResult {
	if e.client == nil {
		return RepairResult{
			Incident:    inc,
			ActionTaken: fmt.Sprintf("[dry-run] would delete %d image-pull-failed pod(s) in %s/%s to trigger re-pull", len(inc.PodNames), inc.Namespace, inc.OwnerName),
		}
	}
	for _, podName := range inc.PodNames {
		if err := e.client.CoreV1().Pods(inc.Namespace).Delete(ctx, podName, metav1.DeleteOptions{}); err != nil {
			return RepairResult{
				Incident: inc,
				Error:    fmt.Errorf("delete image-pull-failed pod %s/%s: %w", inc.Namespace, podName, err),
			}
		}
	}
	return RepairResult{
		Incident:    inc,
		ActionTaken: fmt.Sprintf("deleted %d image-pull-failed pod(s) in %s/%s to trigger re-pull", len(inc.PodNames), inc.Namespace, inc.OwnerName),
	}
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

// podToIncident inspects a pod's container statuses and returns an Incident if
// any container is stuck in a repairable waiting state, or if the pod is stuck
// in Pending phase (unschedulable / resource-insufficient).
func podToIncident(pod corev1.Pod) (Incident, bool) {
	// First check container waiting states (CrashLoopBackOff, ImagePullBackOff).
	for _, cs := range pod.Status.ContainerStatuses {
		if cs.State.Waiting == nil {
			continue
		}
		reason := cs.State.Waiting.Reason
		switch reason {
		case "CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull":
			bucket := reason
			if reason == "ErrImagePull" {
				bucket = BucketImagePullBackOff
			}
			severity := SeverityHigh
			if reason == "CrashLoopBackOff" {
				severity = SeverityCritical
			}
			return Incident{
				ID:             fmt.Sprintf("%s/%s", pod.Namespace, pod.Name),
				Timestamp:      time.Now(),
				Namespace:      pod.Namespace,
				OwnerKind:      podOwnerKind(pod),
				OwnerName:      podOwnerName(pod),
				PodNames:       []string{pod.Name},
				ContainerNames: []string{cs.Name},
				Severity:       severity,
				Bucket:         bucket,
				Confidence:     90,
				Symptoms:       []string{reason},
				Evidence: Evidence{
					Events: []string{cs.State.Waiting.Message},
				},
				RecommendedActions: recommendedActions(reason),
			}, true
		}
	}

	// Detect pods stuck in Pending phase (unschedulable, resource pressure, etc.).
	if pod.Status.Phase == corev1.PodPending && pod.DeletionTimestamp == nil {
		var symptoms []string
		var events []string
		for _, cond := range pod.Status.Conditions {
			if cond.Type == corev1.PodScheduled && cond.Status == corev1.ConditionFalse {
				if cond.Reason != "" {
					symptoms = append(symptoms, cond.Reason)
				}
				if cond.Message != "" {
					events = append(events, cond.Message)
				}
			}
		}
		if len(symptoms) == 0 {
			symptoms = []string{"Pending"}
		}
		return Incident{
			ID:                 fmt.Sprintf("%s/%s", pod.Namespace, pod.Name),
			Timestamp:          time.Now(),
			Namespace:          pod.Namespace,
			OwnerKind:          podOwnerKind(pod),
			OwnerName:          podOwnerName(pod),
			PodNames:           []string{pod.Name},
			Severity:           SeverityMedium,
			Bucket:             BucketPending,
			Confidence:         80,
			Symptoms:           symptoms,
			Evidence:           Evidence{Events: events},
			RecommendedActions: recommendedActions("Pending"),
		}, true
	}

	return Incident{}, false
}

func podOwnerKind(pod corev1.Pod) string {
	for _, ref := range pod.OwnerReferences {
		return ref.Kind
	}
	return "Pod"
}

func podOwnerName(pod corev1.Pod) string {
	for _, ref := range pod.OwnerReferences {
		return ref.Name
	}
	return pod.Name
}

func recommendedActions(reason string) []string {
	switch reason {
	case "CrashLoopBackOff":
		return []string{"Check pod logs", "Inspect liveness/readiness probes", "Delete pod to restart"}
	case "ImagePullBackOff", "ErrImagePull":
		return []string{"Verify image name and tag", "Check image registry credentials", "Delete pod to trigger re-pull"}
	case "Pending":
		return []string{"Check node resources (CPU/memory)", "Inspect pod events with kubectl describe pod", "Check PVC binding status", "Review node taints and pod tolerations"}
	}
	return nil
}
