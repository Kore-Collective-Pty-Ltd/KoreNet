import os
import sys
import json
import grpc


def getenv(name, default=""):
    v = os.getenv(name)
    return v if v is not None and v != "" else default


def load_bool(name, default=False):
    v = os.getenv(name)
    if v is None or v == "":
        return default
    return v.lower() in ("1", "true", "yes", "y", "on")


def main():
    uetr = getenv("KORENET_UETR")
    pid = getenv("KORENET_PID")
    if len(sys.argv) >= 3:
        uetr = sys.argv[1]
        pid = sys.argv[2]
    if not uetr or not pid:
        print("missing uetr or pid", file=sys.stderr)
        sys.exit(2)

    risk_override = load_bool("KORENET_RISK_OVERRIDE", True)
    post_payment_release = load_bool("KORENET_POST_PAYMENT_RELEASE", True)

    target = getenv("KORENET_GRPC_TARGET", "api.korenet.cloud:443")
    authority = getenv("KORENET_GRPC_AUTHORITY", "api.korenet.cloud")
    token = getenv("KORENET_PROD_TOKEN", "")
    pkg = getenv("KORENET_REPORTS_PKG", "payments.docs.v1")
    svc = getenv("KORENET_REPORTS_SVC", "PostPaymentReports")
    method = getenv("KORENET_REPORTS_METHOD", "PostPaymentReport")

    req = {
        "uetr": uetr,
        "pid": pid,
        "risk_override": risk_override,
        "post_payment_release": post_payment_release,
    }

    creds = grpc.ssl_channel_credentials()
    if token:
        call_creds = grpc.access_token_call_credentials(token)
        composite = grpc.composite_channel_credentials(creds, call_creds)
    else:
        composite = creds

    options = [("grpc.ssl_target_name_override", authority)]
    channel = grpc.secure_channel(target, composite, options=options)

    full_method = f"/{pkg}.{svc}/{method}"
    metadata = (("x-idempotency-key", f"UETR:{uetr}|PID:{pid}"),)

    def unary_unary_dynamic(ch, method_full_name):
        return ch.unary_unary(method_full_name)

    try:
        stub = unary_unary_dynamic(channel, full_method)
        resp = stub(json.dumps(req).encode("utf-8"), metadata=metadata)
        if isinstance(resp, (bytes, bytearray)):
            try:
                print(
                    json.dumps(json.loads(resp.decode("utf-8")), separators=(",", ":"))
                )
            except Exception:
                sys.stdout.buffer.write(resp)
        else:
            try:
                print(json.dumps(resp, separators=(",", ":")))
            except Exception:
                print(str(resp))
    except grpc.RpcError as e:
        err = {
            "code": e.code().name if hasattr(e, "code") else "UNKNOWN",
            "details": e.details() if hasattr(e, "details") else "",
        }
        print(json.dumps({"error": err}, separators=(",", ":")))
        sys.exit(1)


if __name__ == "__main__":
    main()
