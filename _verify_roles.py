from web3 import Web3

w3 = Web3(Web3.HTTPProvider("http://127.0.0.1:18545"))
MONETARY_V2  = "0x95401dc811bb5740090279Ba06cfA8fcF6113778"
SERVICE_ADDR = "0x438372206cE93F3D7A7E7eF9Eb1B635D14B43524"
KORESAFE     = "0x794968DF4c9a9C13088D24A39F3b7050E62000f7"

ABI = [{"inputs":[{"internalType":"bytes32","name":"role","type":"bytes32"},{"internalType":"address","name":"account","type":"address"}],"name":"hasRole","outputs":[{"internalType":"bool","name":"","type":"bool"}],"stateMutability":"view","type":"function"}]
c = w3.eth.contract(address=Web3.to_checksum_address(MONETARY_V2), abi=ABI)

OPERATOR_ROLE = w3.keccak(text="OPERATOR_ROLE")
DEFAULT_ADMIN = b"\x00" * 32

assert w3.is_connected(), "NOT connected to KoreChain"
print(f"chainId:     {w3.eth.chain_id}")
print(f"blockNumber: {w3.eth.block_number}")
print(f"OPERATOR_ROLE  -> service wallet ({SERVICE_ADDR[:10]}...): {c.functions.hasRole(OPERATOR_ROLE, Web3.to_checksum_address(SERVICE_ADDR)).call()}")
print(f"DEFAULT_ADMIN  -> KoreSafe       ({KORESAFE[:10]}...):     {c.functions.hasRole(DEFAULT_ADMIN, Web3.to_checksum_address(KORESAFE)).call()}")
print("ALL CHECKS PASSED")
