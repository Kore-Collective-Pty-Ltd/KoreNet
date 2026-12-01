"""Kubernetes action helpers — create a Job from an existing CronJob for
read-only workload triggers (e.g. bank statement refresh). Requires a
namespaced Role granting get cronjobs / create jobs."""
import logging
import uuid

log = logging.getLogger("finalisation-orchestrator.k8s")


def trigger_cronjob(namespace: str, cronjob_name: str, correlation_id: str) -> dict:
    from kubernetes import client, config as k8s_config

    try:
        k8s_config.load_incluster_config()
    except k8s_config.ConfigException:
        k8s_config.load_kube_config()

    batch = client.BatchV1Api()
    cj = batch.read_namespaced_cron_job(cronjob_name, namespace)
    job_name = f"{cronjob_name}-fin-{uuid.uuid4().hex[:10]}"
    job = client.V1Job(
        metadata=client.V1ObjectMeta(
            name=job_name,
            namespace=namespace,
            labels={
                "app.kubernetes.io/managed-by": "finalisation-orchestrator",
                "korenet.cloud/correlation-id": correlation_id[:63],
                "korenet.cloud/triggered-by": "finalisation-orchestrator",
            },
            annotations={
                "korenet.cloud/correlation-id": correlation_id,
                "korenet.cloud/source-cronjob": cronjob_name,
            },
        ),
        spec=client.V1JobSpec(
            backoff_limit=0,
            ttl_seconds_after_finished=3600,
            template=cj.spec.job_template.spec.template,
        ),
    )
    batch.create_namespaced_job(namespace, job)
    log.info("created job %s/%s from cronjob %s", namespace, job_name, cronjob_name)
    return {"jobName": job_name, "namespace": namespace, "cronjob": cronjob_name}
