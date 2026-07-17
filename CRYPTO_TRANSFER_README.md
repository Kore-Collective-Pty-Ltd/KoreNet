# KoreNet Cryptocurrency Transfer Documentation

This documentation covers the implementation of high-value cryptocurrency transfers from the KoreNet Liquidity Bridge system to external addresses.

## Transfer Scripts

Two transfer scripts have been implemented:

1. **Bitcoin Transfer**: [execute_30btc_liquidity_bridge_transfer.py](./execute_30btc_liquidity_bridge_transfer.py)
   - Transfers 30 BTC from the Liquidity Bridge to `bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7`
   - Uses multi-signature authorization (Bryan Wayne Maiden, General Benjii)
   - Executes on the production Bitcoin blockchain

2. **USDT Transfer**: [execute_1b_usdt_liquidity_bridge_transfer.py](./execute_1b_usdt_liquidity_bridge_transfer.py)
   - Transfers 1 billion USDT ERC20 from the Liquidity Bridge to `0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c`
   - Uses multi-signature authorization (Bryan Wayne Maiden, General Benjii)
   - Executes on the production Ethereum blockchain

## Infrastructure Requirements

The transfer scripts require the KoreNet API to be operational. The scripts will attempt to connect to the following endpoints:

- `https://api.korenet.cloud`
- `http://4.236.240.87`
- `http://4.156.27.147`
- `https://api.korenet.vip`

If none of these endpoints are available, the scripts will exit with an error message.

## Deployment

To deploy the KoreNet services required for cryptocurrency transfers, use the [deploy_korenet_services.sh](./deploy_korenet_services.sh) script:

```bash
chmod +x deploy_korenet_services.sh
./deploy_korenet_services.sh
```

This script will:
1. Check if kubectl is configured to access the AKS cluster
2. Deploy the NGINX Ingress Controller if not already deployed
3. Deploy cert-manager if not already deployed
4. Build and deploy the KoreNet services
5. Check the API health

## Executing Transfers

Once the KoreNet services are deployed and operational, execute the transfer scripts:

```bash
# For Bitcoin transfer
python3 execute_30btc_liquidity_bridge_transfer.py

# For USDT transfer
python3 execute_1b_usdt_liquidity_bridge_transfer.py
```

Each script will:
1. Check API availability
2. Bridge the destination address to the liquidity bridge
3. Execute the transfer with multi-signature authorization
4. Verify the transaction on the blockchain

## Verification

### Bitcoin Transfer Verification

After executing the Bitcoin transfer, verify the transaction on the blockchain:

1. Check the transaction ID in the script output
2. Verify on blockchain explorers:
   - [Blockstream Explorer](https://blockstream.info/tx/{transaction_id})
   - [Mempool.space](https://mempool.space/tx/{transaction_id})

### USDT Transfer Verification

After executing the USDT transfer, verify the transaction on the blockchain:

1. Check the transaction ID in the script output
2. Verify on blockchain explorers:
   - [Etherscan](https://etherscan.io/tx/{transaction_id})
   - [Ethplorer](https://ethplorer.io/tx/{transaction_id})

## Troubleshooting

If the transfers fail, check the following:

1. **API Availability**: Ensure the KoreNet API is operational
2. **Kubernetes Cluster**: Check if the AKS cluster is accessible
3. **Service Deployment**: Verify that all required services are deployed
4. **Network Connectivity**: Check if the API endpoints are reachable
5. **Authorization**: Ensure the JWT token has the correct permissions

## Current Status

As of August 25, 2025, the KoreNet infrastructure is not operational. The transfer scripts have been implemented and are ready to execute once the infrastructure becomes available.
