// SPDX-License-Identifier: MIT
pragma solidity ^0.8.23;

contract OmniversalEscrow {
	enum EscrowState { Created, Funded, Released, Refunded, Disputed, Resolved }
	enum AssetType { Crypto, Fiat, CBDC, Token, NFT }

	struct Escrow {
		bytes32 escrowId;
		address depositor;
		address beneficiary;
		address arbiter;
		uint256 amount;
		AssetType assetType;
		string assetSymbol;
		uint256 chainId;
		EscrowState state;
		uint256 createdAt;
		uint256 releaseTime;
		bytes32 conditionHash;
		bool requiresMultiSig;
		uint8 requiredSignatures;
		uint8 currentSignatures;
		mapping(address => bool) hasSigned;
		string koreId;
		string swiftReference;
		string cbdcReference;
	}

	mapping(bytes32 => Escrow) public escrows;
	mapping(address => bytes32[]) public userEscrows;
	mapping(uint256 => bool) public supportedChains;
	mapping(string => bool) public supportedFiats;
	mapping(string => bool) public supportedCBDCs;
	mapping(address => bool) public authorizedSigners;
	mapping(bytes32 => address[]) public escrowSigners;

	event EscrowCreated(bytes32 indexed escrowId, address indexed depositor, address indexed beneficiary, uint256 amount, string assetSymbol);
	event EscrowFunded(bytes32 indexed escrowId, uint256 amount);
	event EscrowReleased(bytes32 indexed escrowId, address indexed beneficiary, uint256 amount);
	event EscrowRefunded(bytes32 indexed escrowId, address indexed depositor, uint256 amount);
	event EscrowDisputed(bytes32 indexed escrowId, address indexed disputer);
	event EscrowResolved(bytes32 indexed escrowId, address indexed resolver);
	event SignatureAdded(bytes32 indexed escrowId, address indexed signer);
	event ChainSupported(uint256 indexed chainId);
	event FiatSupported(string fiatCode);
	event CBDCSupported(string cbdcCode);

	modifier onlyDepositor(bytes32 escrowId) {
		require(escrows[escrowId].depositor == msg.sender, "Not depositor");
		_;
	}

	modifier onlyArbiter(bytes32 escrowId) {
		require(escrows[escrowId].arbiter == msg.sender, "Not arbiter");
		_;
	}

	modifier onlyAuthorizedSigner() {
		require(authorizedSigners[msg.sender], "Not authorized signer");
		_;
	}

	modifier inState(bytes32 escrowId, EscrowState state) {
		require(escrows[escrowId].state == state, "Invalid state");
		_;
	}

	constructor() {
		authorizedSigners[msg.sender] = true;
		_initializeSupportedChains();
		_initializeSupportedFiats();
		_initializeSupportedCBDCs();
	}

	function createEscrow(
		address beneficiary,
		address arbiter,
		uint256 amount,
		AssetType assetType,
		string memory assetSymbol,
		uint256 chainId,
		uint256 releaseTime,
		bytes32 conditionHash,
		bool requiresMultiSig,
		uint8 requiredSignatures,
		string memory koreId
	) external returns (bytes32) {
		require(beneficiary != address(0), "Invalid beneficiary");
		require(amount > 0, "Invalid amount");

		if (assetType == AssetType.Crypto) {
			require(supportedChains[chainId], "Chain not supported");
		} else if (assetType == AssetType.Fiat) {
			require(supportedFiats[assetSymbol], "Fiat not supported");
		} else if (assetType == AssetType.CBDC) {
			require(supportedCBDCs[assetSymbol], "CBDC not supported");
		}

		bytes32 escrowId = keccak256(abi.encodePacked(msg.sender, beneficiary, amount, assetSymbol, block.timestamp, koreId));
		Escrow storage escrow = escrows[escrowId];
		escrow.escrowId = escrowId;
		escrow.depositor = msg.sender;
		escrow.beneficiary = beneficiary;
		escrow.arbiter = arbiter;
		escrow.amount = amount;
		escrow.assetType = assetType;
		escrow.assetSymbol = assetSymbol;
		escrow.chainId = chainId;
		escrow.state = EscrowState.Created;
		escrow.createdAt = block.timestamp;
		escrow.releaseTime = releaseTime;
		escrow.conditionHash = conditionHash;
		escrow.requiresMultiSig = requiresMultiSig;
		escrow.requiredSignatures = requiredSignatures;
		escrow.currentSignatures = 0;
		escrow.koreId = koreId;

		userEscrows[msg.sender].push(escrowId);
		userEscrows[beneficiary].push(escrowId);

		emit EscrowCreated(escrowId, msg.sender, beneficiary, amount, assetSymbol);
		return escrowId;
	}

	function fundEscrow(bytes32 escrowId) external payable onlyDepositor(escrowId) inState(escrowId, EscrowState.Created) {
		Escrow storage escrow = escrows[escrowId];
		require(msg.value == escrow.amount, "Incorrect amount");
		escrow.state = EscrowState.Funded;
		emit EscrowFunded(escrowId, msg.value);
	}

	function addSignature(bytes32 escrowId) external onlyAuthorizedSigner inState(escrowId, EscrowState.Funded) {
		Escrow storage escrow = escrows[escrowId];
		require(escrow.requiresMultiSig, "Multi-sig not required");
		require(!escrow.hasSigned[msg.sender], "Already signed");
		escrow.hasSigned[msg.sender] = true;
		escrow.currentSignatures++;
		escrowSigners[escrowId].push(msg.sender);
		emit SignatureAdded(escrowId, msg.sender);
	}

	function releaseEscrow(bytes32 escrowId) external inState(escrowId, EscrowState.Funded) {
		Escrow storage escrow = escrows[escrowId];
		require(msg.sender == escrow.depositor || msg.sender == escrow.arbiter || (escrow.releaseTime > 0 && block.timestamp >= escrow.releaseTime), "Not authorized to release");
		if (escrow.requiresMultiSig) {
			require(escrow.currentSignatures >= escrow.requiredSignatures, "Insufficient signatures");
		}
		escrow.state = EscrowState.Released;
		payable(escrow.beneficiary).transfer(escrow.amount);
		emit EscrowReleased(escrowId, escrow.beneficiary, escrow.amount);
	}

	function refundEscrow(bytes32 escrowId) external inState(escrowId, EscrowState.Funded) {
		Escrow storage escrow = escrows[escrowId];
		require(msg.sender == escrow.arbiter || msg.sender == escrow.beneficiary, "Not authorized to refund");
		escrow.state = EscrowState.Refunded;
		payable(escrow.depositor).transfer(escrow.amount);
		emit EscrowRefunded(escrowId, escrow.depositor, escrow.amount);
	}

	function disputeEscrow(bytes32 escrowId) external inState(escrowId, EscrowState.Funded) {
		Escrow storage escrow = escrows[escrowId];
		require(msg.sender == escrow.depositor || msg.sender == escrow.beneficiary, "Not authorized to dispute");
		escrow.state = EscrowState.Disputed;
		emit EscrowDisputed(escrowId, msg.sender);
	}

	function resolveDispute(bytes32 escrowId, bool releaseToBeneficiary) external onlyArbiter(escrowId) inState(escrowId, EscrowState.Disputed) {
		Escrow storage escrow = escrows[escrowId];
		escrow.state = EscrowState.Resolved;
		if (releaseToBeneficiary) {
			payable(escrow.beneficiary).transfer(escrow.amount);
			emit EscrowReleased(escrowId, escrow.beneficiary, escrow.amount);
		} else {
			payable(escrow.depositor).transfer(escrow.amount);
			emit EscrowRefunded(escrowId, escrow.depositor, escrow.amount);
		}
		emit EscrowResolved(escrowId, msg.sender);
	}

	function getEscrow(bytes32 escrowId) external view returns (
		address depositor,
		address beneficiary,
		address arbiter,
		uint256 amount,
		AssetType assetType,
		string memory assetSymbol,
		uint256 chainId,
		EscrowState state,
		uint256 createdAt,
		uint256 releaseTime,
		string memory koreId
	) {
		Escrow storage escrow = escrows[escrowId];
		return (
			escrow.depositor,
			escrow.beneficiary,
			escrow.arbiter,
			escrow.amount,
			escrow.assetType,
			escrow.assetSymbol,
			escrow.chainId,
			escrow.state,
			escrow.createdAt,
			escrow.releaseTime,
			escrow.koreId
		);
	}

	function getUserEscrows(address user) external view returns (bytes32[] memory) {
		return userEscrows[user];
	}

	function addAuthorizedSigner(address signer) external {
		require(authorizedSigners[msg.sender], "Not authorized");
		authorizedSigners[signer] = true;
	}

	function _initializeSupportedChains() private {
		supportedChains[1] = true;
		supportedChains[10] = true;
		supportedChains[56] = true;
		supportedChains[137] = true;
		supportedChains[324] = true;
		supportedChains[8453] = true;
		supportedChains[42161] = true;
		supportedChains[43114] = true;
		supportedChains[59144] = true;
		supportedChains[534352] = true;
		emit ChainSupported(1);
	}

	function _initializeSupportedFiats() private {
		supportedFiats["USD"] = true;
		supportedFiats["EUR"] = true;
		supportedFiats["GBP"] = true;
		supportedFiats["JPY"] = true;
		supportedFiats["CNY"] = true;
		supportedFiats["CHF"] = true;
		supportedFiats["CAD"] = true;
		supportedFiats["AUD"] = true;
		supportedFiats["ZAR"] = true;
		supportedFiats["INR"] = true;
		emit FiatSupported("USD");
	}

	function _initializeSupportedCBDCs() private {
		supportedCBDCs["DCUSD"] = true;
		supportedCBDCs["DCEUR"] = true;
		supportedCBDCs["DCCNY"] = true;
		supportedCBDCs["DCGBP"] = true;
		supportedCBDCs["DCJPY"] = true;
		supportedCBDCs["DCINR"] = true;
		emit CBDCSupported("DCUSD");
	}
}