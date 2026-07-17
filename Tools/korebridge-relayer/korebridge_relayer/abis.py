"""Minimal ABIs for the events/functions the relayer touches.

Kept intentionally small (not the full compiled artifacts) so the relayer
only depends on the surface it actually uses.
"""

ESCROW_VAULT_ABI = [
    {
        "type": "event",
        "name": "Locked",
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "lockId", "type": "uint256"},
            {"indexed": True, "name": "asset", "type": "address"},
            {"indexed": True, "name": "depositor", "type": "address"},
            {"indexed": False, "name": "amount", "type": "uint256"},
            {"indexed": False, "name": "destChainId", "type": "uint256"},
            {"indexed": False, "name": "destRecipient", "type": "bytes32"},
        ],
    },
    {
        "type": "function",
        "name": "releasedBurns",
        "stateMutability": "view",
        "inputs": [{"name": "", "type": "bytes32"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "function",
        "name": "releaseFromBurn",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "destChainId", "type": "uint256"},
            {"name": "burnId", "type": "uint256"},
            {"name": "asset", "type": "address"},
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
            {"name": "signatures", "type": "bytes[]"},
        ],
        "outputs": [],
    },
]

LOCKMINT_BRIDGE_ABI = [
    {
        "type": "event",
        "name": "BurnForUnlock",
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "burnId", "type": "uint256"},
            {"indexed": True, "name": "wrapped", "type": "address"},
            {"indexed": True, "name": "burner", "type": "address"},
            {"indexed": False, "name": "amount", "type": "uint256"},
            {"indexed": False, "name": "originChainId", "type": "uint256"},
            {"indexed": False, "name": "originRecipient", "type": "bytes32"},
        ],
    },
    {
        "type": "function",
        "name": "registrations",
        "stateMutability": "view",
        "inputs": [{"name": "", "type": "bytes32"}],
        "outputs": [
            {"name": "wrapped", "type": "address"},
            {"name": "originChainId", "type": "uint256"},
            {"name": "originToken", "type": "address"},
            {"name": "enabled", "type": "bool"},
        ],
    },
    {
        "type": "function",
        "name": "consumedLocks",
        "stateMutability": "view",
        "inputs": [{"name": "", "type": "bytes32"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "function",
        "name": "mintFromLock",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "originChainId", "type": "uint256"},
            {"name": "lockId", "type": "uint256"},
            {"name": "originToken", "type": "address"},
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
            {"name": "signatures", "type": "bytes[]"},
        ],
        "outputs": [],
    },
]

WRAPPED_ASSET_ABI = [
    {
        "type": "function",
        "name": "originToken",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "address"}],
    },
    {
        "type": "function",
        "name": "originChainId",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
]
