# KoreNet SwiftNet Gateway - Ready-to-Run Bundle

This bundle packages a minimal KoreNet payment delivery gateway that:
- Validates IBANs (mod-97)
- Builds `pain.001.001.03` payload
- Applies XSLT transform to `pacs.008` (if XSLT present)
- Signs payload with HMAC-SHA256
- Delivers via mTLS HTTPS to a target dServer endpoint

## Included files
- `main.py` - sender (executable)
- `pain001-to-pacs008.xslt` - XSLT transform (pain.001 -> pacs.008)
- `deployment_topology.json` - deployment topology + omniversal infra summary
- `requirements.txt` - Python deps
- `README.md` - this file

## PR & Omniversal Infra
Applied deploy notes per PR: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/1013

## Quickstart (Linux)
1. Create a Python virtualenv and install deps:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
2. Place your mTLS certs at the paths configured in `main.py` or export env vars.
3. Run:
   ```bash
   python3 main.py
   ```

## Security Notes
- Replace placeholder secrets with secure Key Vault or HashiCorp Vault references.
- Do NOT commit real certificates into source control.
- Rotate `HMAC_SECRET` frequently.
