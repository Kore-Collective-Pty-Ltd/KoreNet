package main

import (
	"testing"

	admissionv1 "k8s.io/api/admission/v1"
	"k8s.io/apimachinery/pkg/runtime"
)

// mustAdmissionReview wraps a raw (marshalled) Deployment into an
// AdmissionReview suitable for passing to mutateDeployment.
func mustAdmissionReview(t *testing.T, raw []byte) *admissionv1.AdmissionReview {
	t.Helper()
	return &admissionv1.AdmissionReview{
		Request: &admissionv1.AdmissionRequest{
			UID:    "test-uid",
			Object: runtime.RawExtension{Raw: raw},
		},
	}
}
