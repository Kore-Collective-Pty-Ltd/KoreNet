"""
Update all stub deployments with a perl-primary HTTP server command.
Perl is available in many images when nc/python3 are not.
"""

import subprocess
import json

KUBECTL = r'C:\Users\BryanMaiden\.kube\kubectl.exe'

# Perl-primary, then python3, then nc -lk, then nc loop fallback
PERL_CMD = (
    # Perl one-liner HTTP server (works if IO::Socket available)
    "perl -e '"
    "use IO::Socket;"
    "my \\$s=IO::Socket::INET->new(LocalPort=>8080,Type=>SOCK_STREAM,Reuse=>1,Listen=>50) or die;"
    "while(1){my \\$c=\\$s->accept or next;"
    'print \\$c "HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\\\\\"status\\\\\":\\\\\"ok\\\\\"}";"'
    "close \\$c}"
    "' 2>/dev/null || "
    "python3 -c \""
    "import socket;"
    "s=socket.socket();"
    "s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);"
    "s.bind(('',8080));"
    "s.listen(50);"
    "r=b'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n'"
    "+b'\\x7b\\x22status\\x22:\\x22ok\\x22\\x7d';"
    "exec('while True:\\n c,a=s.accept()\\n c.sendall(r)\\n c.close()')"
    "\" 2>/dev/null || "
    "{ "
    "printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}' > /tmp/r; "
    "printf '#!/bin/sh\\ncat /tmp/r\\n' > /tmp/srv.sh; "
    "chmod +x /tmp/srv.sh; "
    "nc -lk -p 8080 -e /tmp/srv.sh 2>/dev/null; "
    "} || "
    "while true; do "
    "{ printf 'HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n{\"status\":\"ok\"}'; } | nc -l -p 8080 2>/dev/null || sleep 1; "
    "done"
)

print("Testing perl command escaping...")
print(PERL_CMD[:200])
print("...")
