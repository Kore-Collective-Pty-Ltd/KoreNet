#!/bin/bash

cd "$(dirname "$0")"

python3 -m grpc_tools.protoc \
    -I. \
    --python_out=. \
    --grpc_python_out=. \
    rollback.proto

echo "✅ Generated rollback_pb2.py and rollback_pb2_grpc.py"
