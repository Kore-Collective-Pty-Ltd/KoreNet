"""Insert an HS256 fleet-service-token fallback into omega* JWT verifiers.

For each services/omega*/**/security.py whose verify() is RS256-only, insert an
HS256 accept-path immediately before the missing-public-key check. The inserted
block:

  * activates only when a shared KORENET_JWT_SECRET is configured,
  * applies only when the token's header alg is HS256,
  * verifies the HMAC signature, exp/iat (via require), and then validates
    iss/aud against the fleet service-token contract
    ({settings.korenet_jwt_issuer, settings.auth_issuer, "korenet.cloud"} /
     {settings.korenet_jwt_audience, settings.auth_audience, "api.korenet.cloud"}),
  * returns claims marked verified with auth_method recorded.

Anything else falls through to the existing RS256 fleet verification unchanged.
Authentication stays enforced; the fallback never accepts unsigned or
misclaimed tokens.
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BLOCK_TEMPLATE = '''
        # Fleet service-token path: MCP intelligence callers authenticate with a
        # shared HS256 JWT (KORENET_JWT_SECRET) under the service-token contract.
        # Signature, exp/iat, iss and aud are all verified; anything else falls
        # through to RS256 fleet verification below.
        if self._settings.korenet_jwt_secret:
            try:
                import jwt  # PyJWT

                _svc_alg = jwt.get_unverified_header(token).get("alg")
            except Exception:
                _svc_alg = None
            if _svc_alg == "HS256":
                try:
                    claims = jwt.decode(
                        token,
                        self._settings.korenet_jwt_secret,
                        algorithms=["HS256"],
                        options={{
                            "verify_aud": False,
                            "verify_iss": False,
                            "require": ["exp", "iat", "iss", "aud"],
                        }},
                    )
                    if claims.get("iss") not in {{
                        self._settings.korenet_jwt_issuer,
                        self._settings.auth_issuer,
                        "korenet.cloud",
                    }} or claims.get("aud") not in {{
                        self._settings.korenet_jwt_audience,
                        self._settings.auth_audience,
                        "api.korenet.cloud",
                    }}:
                        raise SecurityError(
                            "JWT_CLAIMS_REJECTED",
                            "Service-token issuer/audience not recognised.",
                            http_status=401,
                        )
                    claims["{vkey}"] = True
                    claims["_auth_method"] = "hs256-fleet-service"
                    return claims
                except SecurityError:
                    raise
                except Exception as exc:
                    raise SecurityError(
                        "JWT_INVALID",
                        f"JWT verification failed: {{exc}}",
                        http_status=401,
                    ) from exc

'''

patched = []
skipped = []

for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "services")):
    if "security.py" not in files:
        continue
    if not re.search(r"services[\\/]omega\d{2}[\\/]", dirpath):
        continue
    path = os.path.join(dirpath, "security.py")
    with open(path, "r", encoding="utf-8") as fh:
        src = fh.read()

    if "hs256-fleet-service" in src:
        skipped.append(path)  # already patched
        continue

    if 'algorithms=["RS256"]' not in src:
        skipped.append(path)
        continue

    vkey = "_verified" if '"_verified"' in src else "verified"

    # Anchor: the missing-public-key check inside verify().
    anchor = None
    for cand in (
        "        if not self._settings.jwt_public_key:",
        "        public_key = self._settings.jwt_public_key",
    ):
        if cand in src:
            anchor = cand
            break
    if anchor is None:
        skipped.append(path)
        continue

    src = src.replace(anchor, BLOCK_TEMPLATE.format(vkey=vkey) + anchor, 1)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(src)
    patched.append(path)

print("PATCHED (%d):" % len(patched))
for p in patched:
    print("  ", os.path.relpath(p, ROOT))
print("SKIPPED (%d):" % len(skipped))
for p in skipped:
    print("  ", os.path.relpath(p, ROOT))
