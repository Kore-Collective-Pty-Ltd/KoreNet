import asyncio, os, sys

# Find DB URL from all env vars
for k, v in sorted(os.environ.items()):
    if any(x in k.upper() for x in ['DATABASE', 'POSTGRES', 'PG', 'DB_URL', 'DB_HOST']):
        print(f"{k}={v}")
