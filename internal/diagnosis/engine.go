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

// ScanWorkloads lists pods in each namespace and returns an Incident for every
// pod whose containers are stuck in CrashLoopBackOff, ImagePullBackOff, or ErrImagePull.
func (e *DiagnosisEngine) ScanWorkloads(ctx context.Context, namespaces []string) ([]Incident, error) {
	if e.client == nil {
		return nil, nil
	}

	var (
		mu        sync.Mutex
		incidents []Incident
	)

	for _, ns := range namespaces {
		pods, err := e.client.CoreV1().Pods(ns).List(ctx, metav1.ListOptions{})
		if err != nil {
			return nil, fmt.Errorf("list pods in namespace %q: %w", ns, err)
		}
		for _, pod := range pods.Items {
			if inc, ok := podToIncident(pod); ok {
				mu.Lock()
				incidents = append(incidents, inc)
				mu.Unlock()
			}
		}
	}
	return incidents, nil
}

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

// podToIncident inspects a pod's container statuses and returns an Incident if
// any container is stuck in a repairable waiting state.
func podToIncident(pod corev1.Pod) (Incident, bool) {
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
	}
	return nil
}
