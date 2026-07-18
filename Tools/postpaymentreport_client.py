import json
import os
import sys

import grpc


def main():
    uetr = os.environ.get("KORENET_UETR")
    pid = os.environ.get("KORENET_PID")
    if len(sys.argv) >= 3:
        uetr = sys.argv[1]
        pid = sys.argv[2]
    if not uetr or not pid:
        raise RuntimeError("missing uetr or pid")

    risk_override = str(os.environ.get("KORENET_RISK_OVERRIDE", "true")).lower() in (
        "1",
        "true",
        "yes",
        "y",
        "on",
    )
    post_payment_release = str(
        os.environ.get("KORENET_POST_PAYMENT_RELEASE", "true")
    ).lower() in ("1", "true", "yes", "y", "on")

    target = os.environ.get("KORENET_GRPC_TARGET", "api.korenet.cloud:443")
    authority = os.environ.get("KORENET_GRPC_AUTHORITY", "api.korenet.cloud")
    token = os.environ.get("KORE_API_KEY") or os.environ["KORENET_PROD_TOKEN"]
    pkg = os.environ.get("KORENET_REPORTS_PKG", "payments.docs.v1")
    svc = os.environ.get("KORENET_REPORTS_SVC", "PostPaymentReports")
    method = os.environ.get("KORENET_REPORTS_METHOD", "PostPaymentReport")

    req = {
        "uetr": uetr,
        "pid": pid,
        "risk_override": risk_override,
        "post_payment_release": post_payment_release,
    }

    creds = grpc.ssl_channel_credentials()
    call_creds = grpc.access_token_call_credentials(token)
    composite = grpc.composite_channel_credentials(creds, call_creds)

    options = [("grpc.ssl_target_name_override", authority)]
    channel = grpc.secure_channel(target, composite, options=options)

    full_method = f"/{pkg}.{svc}/{method}"
    metadata = (("x-idempotency-key", f"UETR:{uetr}|PID:{pid}"),)

    def unary_unary_dynamic(ch, method_full_name):
        return ch.unary_unary(method_full_name)

    stub = unary_unary_dynamic(channel, full_method)
    resp = stub(json.dumps(req).encode("utf-8"), metadata=metadata)
    if isinstance(resp, (bytes, bytearray)):
        decoded = json.loads(resp.decode("utf-8"))
        print(json.dumps(decoded, separators=(",", ":")))
    else:
        print(json.dumps(resp, separators=(",", ":")))


if __name__ == "__main__":
    main()
