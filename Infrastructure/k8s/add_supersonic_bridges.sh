#!/bin/bash
bridges=("ethereum-tron" "ethereum-polygon" "ethereum-avalanche" "ethereum-arbitrum" "bitcoin-bsc" "bitcoin-tron" "bsc-polygon" "tron-polygon" "polygon-avalanche" "avalanche-arbitrum")

for bridge in "${bridges[@]}"; do
    sed -i "/${bridge}-bridge/,/resources:/{/resources:/i\\        - name: SUPERSONIC_ENABLED\\n          value: \"true\"\\n        - name: SUPERSONIC_PARALLEL_PROCESSING\\n          value: \"true\"\\n        - name: SUPERSONIC_BATCH_SIZE\\n          value: \"500\"\\n        - name: SUPERSONIC_CACHE_ENABLED\\n          value: \"true\"\\n        - name: SUPERSONIC_COMPRESSION\\n          value: \"true\"\\n        - name: SUPERSONIC_ASYNC_BRIDGE\\n          value: \"true\"
}" bridges-deployment.yaml
done
