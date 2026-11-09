# Atomic NGINX configuration publication candidate

This candidate addresses an in-place publication hazard in the inspected
ingress-nginx `controller-v1.13.2` source at commit
`8f39a704d8a9b76a7167f2892d684ec3eb656c01`.

Its `OnUpdate` validates a generated configuration, overwrites the live
`nginx.conf` with `os.WriteFile`, then signals the NGINX master asynchronously.
A subsequent rewrite can truncate or change the inode while the master reads it.
Production logs show short `pread()` reads and malformed directives; these
support this failure mechanism but do not prove every production error has the
same cause.

`prepare_source.py` accepts only the reviewed upstream file hash. It changes
one publication call and adds the helper/tests to an isolated upstream checkout.
The helper writes, syncs and closes a temporary file in the same directory, then
renames it over the live configuration. Existing readers retain the complete old
inode. Temporary files are removed on failure; the existing target is untouched
until rename succeeds. NGINX configuration validation, reload signalling,
authentication, snippets, TLS and controller authority remain unchanged.

Run the standalone Linux tests with the existing Go toolchain:

```powershell
docker run --rm --network none --mount "type=bind,source=$PWD,target=/work,readonly" --workdir /work/infra/ingress-nginx/atomic-config golang:1.26.8-bookworm go test -race atomic_config.go atomic_config_test.go
```

Use a pinned copy of the official source and preserve its license notices.
Build an immutable candidate using the official controller build settings and
the exact current production image as the runtime parent. This directory does
not deploy anything. Production promotion requires separate reviewed rollback
evidence, confirmation, trusted approval, PNR and kill-switch checks.

Acceptance must include both replicas' actual configuration/reload behavior and
the registered callback route. Kubernetes Ready, controller reload-success logs
or offline reproduction alone are not sufficient production acceptance.
