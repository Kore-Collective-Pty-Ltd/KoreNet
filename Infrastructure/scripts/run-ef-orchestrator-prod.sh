#!/bin/bash
# Execute EF Orchestrator (Migration Runner) on Production
# This triggers Entity Framework Core migrations for Fabric.Data

set -e

NAMESPACE="korenet-prod"
CRONJOB_NAME="migration-runner"
TIMESTAMP=$(date +"%Y%m%d-%H%M%S")
JOB_NAME="migration-runner-manual-${TIMESTAMP}"

echo "=================================================="
echo "EF Orchestrator Manual Execution"
echo "=================================================="
echo "Namespace: ${NAMESPACE}"
echo "CronJob: ${CRONJOB_NAME}"
echo "Job Name: ${JOB_NAME}"
echo "Timestamp: ${TIMESTAMP}"
echo ""

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    echo "ERROR: kubectl not found in PATH"
    exit 1
fi

# Check if CronJob exists
echo "Checking if CronJob exists..."
if ! kubectl get cronjob ${CRONJOB_NAME} -n ${NAMESPACE} &> /dev/null; then
    echo "ERROR: CronJob ${CRONJOB_NAME} not found in namespace ${NAMESPACE}"
    exit 1
fi

echo "✓ CronJob found"
echo ""

# Create manual job from CronJob
echo "Creating manual job from CronJob..."
kubectl create job ${JOB_NAME} \
    --from=cronjob/${CRONJOB_NAME} \
    -n ${NAMESPACE}

if [ $? -ne 0 ]; then
    echo "ERROR: Failed to create job"
    exit 1
fi

echo "✓ Job created successfully"
echo ""

# Wait for pod to be created
echo "Waiting for pod to be created..."
sleep 5

# Get pod name
POD_NAME=$(kubectl get pods -n ${NAMESPACE} \
    -l job-name=${JOB_NAME} \
    -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)

if [ -z "$POD_NAME" ]; then
    echo "WARNING: Pod not yet created. Waiting longer..."
    sleep 10
    POD_NAME=$(kubectl get pods -n ${NAMESPACE} \
        -l job-name=${JOB_NAME} \
        -o jsonpath='{.items[0].metadata.name}' 2>/dev/null)
fi

if [ -z "$POD_NAME" ]; then
    echo "ERROR: Pod not found for job ${JOB_NAME}"
    echo "Check job status with: kubectl describe job ${JOB_NAME} -n ${NAMESPACE}"
    exit 1
fi

echo "✓ Pod created: ${POD_NAME}"
echo ""

# Show pod status
echo "Current pod status:"
kubectl get pod ${POD_NAME} -n ${NAMESPACE}
echo ""

# Follow logs
echo "Following EF orchestrator logs..."
echo "Press Ctrl+C to stop following logs (job will continue running)"
echo "=================================================="
echo ""

kubectl logs -f ${POD_NAME} -n ${NAMESPACE}

# Check final status
echo ""
echo "=================================================="
echo "Checking final job status..."
kubectl get job ${JOB_NAME} -n ${NAMESPACE}
echo ""

# Show pod final status
echo "Pod final status:"
kubectl get pod ${POD_NAME} -n ${NAMESPACE}
echo ""

# Check if successful
JOB_STATUS=$(kubectl get job ${JOB_NAME} -n ${NAMESPACE} -o jsonpath='{.status.succeeded}' 2>/dev/null)

if [ "$JOB_STATUS" = "1" ]; then
    echo "✓ EF Orchestrator completed successfully!"
    echo ""
    echo "EF Core migrations have been applied to production."
    exit 0
else
    echo "⚠ Job may have failed or is still running"
    echo ""
    echo "Check logs with:"
    echo "  kubectl logs ${POD_NAME} -n ${NAMESPACE}"
    echo ""
    echo "Check job status with:"
    echo "  kubectl describe job ${JOB_NAME} -n ${NAMESPACE}"
    echo ""
    echo "Delete job (if needed) with:"
    echo "  kubectl delete job ${JOB_NAME} -n ${NAMESPACE}"
    exit 1
fi
