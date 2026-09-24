"""Read-only ACR manifest checks using requested repositories and runtime digests."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


def collect_usage(snapshot, registry, candidates=None):
    usage = {}
    unknown = []
    for pod in snapshot["items"]:
        metadata = pod["metadata"]
        pod_ref = f'{metadata["namespace"]}/{metadata["name"]}'
        if candidates is not None and pod_ref not in candidates:
            continue
        status = pod.get("status") or {}
        if status.get("phase") != "Running":
            continue
        for spec_field, status_field in (
            ("containers", "containerStatuses"),
            ("initContainers", "initContainerStatuses"),
        ):
            specs = {
                container["name"]: container
                for container in pod["spec"].get(spec_field, [])
            }
            for container in status.get(status_field) or []:
                if not container.get("ready") or not container.get("state", {}).get(
                    "running"
                ):
                    continue
                name = container["name"]
                requested = specs.get(name, {}).get("image", "")
                if not requested.startswith(f"{registry}/"):
                    continue
                repository = requested[len(registry) + 1 :].split("@", 1)[0]
                repository = repository.rsplit(":", 1)[0]
                image_id = container.get("imageID", "")
                match = re.search(r"(?:@|://)(sha256:[0-9a-f]{64})$", image_id)
                if not match or not re.fullmatch(r"[a-z0-9._/-]+", repository):
                    unknown.append(
                        {
                            "pod": pod_ref,
                            "container": name,
                            "reason": "invalid_image_reference",
                        }
                    )
                    continue
                key = (repository, match.group(1))
                usage.setdefault(key, []).append(
                    {
                        "pod": pod_ref,
                        "container": name,
                        "requestedImage": requested,
                        "runtimeImageID": image_id,
                    }
                )
    return usage, unknown


def command_output(arguments, timeout):
    executable = shutil.which(arguments[0])
    if executable is None:
        raise RuntimeError("required_executable_unavailable")
    result = subprocess.run(
        [executable, *arguments[1:]],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )
    if result.returncode:
        raise RuntimeError("external_command_failed")
    return result.stdout


def check_manifest(registry, refresh_token, key):
    repository, digest = key
    result = {"repository": repository, "digest": digest}
    try:
        body = urllib.parse.urlencode(
            {
                "grant_type": "refresh_token",
                "service": registry,
                "scope": f"repository:{repository}:pull",
                "refresh_token": refresh_token,
            }
        ).encode()
        request = urllib.request.Request(f"https://{registry}/oauth2/token", data=body)
        with urllib.request.urlopen(request, timeout=20) as response:
            token = json.load(response)["access_token"]
        request = urllib.request.Request(
            f"https://{registry}/v2/{repository}/manifests/{digest}",
            method="HEAD",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": ",".join(
                    (
                        "application/vnd.docker.distribution.manifest.v2+json",
                        "application/vnd.oci.image.manifest.v1+json",
                        "application/vnd.docker.distribution.manifest.list.v2+json",
                        "application/vnd.oci.image.index.v1+json",
                    )
                ),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20):
                result["status"] = "present"
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            result.update(status="not_found", httpStatus=404)
    except Exception as error:
        result.update(status="unknown", errorType=type(error).__name__)
    return result


def summarize(results, unknown):
    missing = [item for item in results if item["status"] == "not_found"]
    return {
        "checkedPairs": len(results),
        "presentPairs": sum(item["status"] == "present" for item in results),
        "notFoundPairs": len(missing),
        "unknownPairs": sum(item["status"] == "unknown" for item in results),
        "unknownContainers": len(unknown),
        "distinctPodsWithNotFoundManifest": len(
            {ref["pod"] for item in missing for ref in item["containers"]}
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("--registry", required=True)
    parser.add_argument("--candidates", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9]{5,50}", args.registry):
        parser.error("registry must be an Azure registry name")
    if args.output.exists():
        parser.error("output already exists; use a new receipt path")
    correlation_id = str(uuid.uuid4())
    registry = f"{args.registry}.azurecr.io"

    def emit(event_type, severity="INFO", **fields):
        print(
            json.dumps(
                {
                    "source": "audit-running-image-availability",
                    "correlationId": correlation_id,
                    "timestampUtc": datetime.now(timezone.utc).isoformat(),
                    "severity": severity,
                    "eventType": event_type,
                    **fields,
                }
            ),
            file=sys.stderr,
            flush=True,
        )

    try:
        candidates = None
        if args.candidates:
            records = json.loads(args.candidates.read_text(encoding="utf-8-sig"))
            candidates = {pod for record in records for pod in record["pods"]}
        snapshot = json.loads(
            command_output(
                [
                    "kubectl",
                    "--context",
                    args.context,
                    "--request-timeout=90s",
                    "get",
                    "pods",
                    "-A",
                    "-o",
                    "json",
                ],
                timeout=120,
            )
        )
        usage, unknown = collect_usage(snapshot, registry, candidates)
        refresh_token = command_output(
            [
                "az",
                "acr",
                "login",
                "--name",
                args.registry,
                "--expose-token",
                "--query",
                "refreshToken",
                "-o",
                "tsv",
                "--only-show-errors",
            ],
            timeout=60,
        ).strip()
        if not refresh_token:
            raise RuntimeError("registry_credential_unavailable")
        emit("audit.started", pairs=len(usage))
        results = []
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                key: pool.submit(check_manifest, registry, refresh_token, key)
                for key in sorted(usage)
            }
            for key, future in futures.items():
                result = future.result()
                result["containers"] = usage[key]
                results.append(result)
                if result["status"] == "unknown":
                    emit(
                        "audit.lookup_failed",
                        "ERROR",
                        repository=key[0],
                        digest=key[1],
                        errorType=result["errorType"],
                    )
        summary = summarize(results, unknown)
        report = {
            "correlationId": correlation_id,
            "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "context": args.context,
            "registry": registry,
            "scope": "ready running containers; requested repository plus runtime digest",
            "limitation": "404 does not prove deletion, permanent loss, or application failure",
            "candidatePods": sorted(candidates) if candidates is not None else None,
            "summary": summary,
            "results": results,
            "unknownContainers": unknown,
        }
        with args.output.open("x", encoding="utf-8") as receipt:
            json.dump(report, receipt, indent=2)
        emit("audit.completed", **summary)
        return 2 if summary["unknownPairs"] or unknown else 0
    except Exception as error:
        emit("audit.failed", "ERROR", errorType=type(error).__name__)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
