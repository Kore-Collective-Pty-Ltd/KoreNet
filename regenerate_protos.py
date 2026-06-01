#!/usr/bin/env python
"""Regenerate protobuf files with compatible version."""
import subprocess
import sys
import os

# Change to proto directory
proto_dir = r'c:\Code\KoreNetFinal\KoreNet\services\database\proto'
workspace_root = r'c:\Code\KoreNetFinal\KoreNet'

os.chdir(proto_dir)

# Run protoc with grpcio-tools
cmd = [
    sys.executable, '-m', 'grpc_tools.protoc',
    '-I.', 
    f'--python_out={workspace_root}',
    f'--grpc_python_out={workspace_root}',
    'database_service.proto'
]

print(f"Running: {' '.join(cmd)}")
result = subprocess.run(cmd, capture_output=True, text=True)
print(result.stdout)
if result.stderr:
    print("STDERR:", result.stderr)
print(f"Return code: {result.returncode}")

# List generated files
gen_files = [
    os.path.join(workspace_root, 'database_service_pb2.py'),
    os.path.join(workspace_root, 'database_service_pb2_grpc.py')
]
print("\nGenerated files:")
for f in gen_files:
    if os.path.exists(f):
        size = os.path.getsize(f)
        print(f"  ✓ {f} ({size} bytes)")
    else:
        print(f"  ✗ {f} NOT FOUND")
