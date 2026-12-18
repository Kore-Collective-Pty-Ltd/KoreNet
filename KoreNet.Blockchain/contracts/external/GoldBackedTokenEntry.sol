// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

contract GoldBackedToken is ERC20, AccessControl, ReentrancyGuard, Pausable {
	bytes32 public constant MINTER_ROLE = keccak256("MINTER_ROLE");
	bytes32 public constant BURNER_ROLE = keccak256("BURNER_ROLE");
	bytes32 public constant AUDITOR_ROLE = keccak256("AUDITOR_ROLE");
	bytes32 public constant CUSTODIAN_ROLE = keccak256("CUSTODIAN_ROLE");

	struct GoldReserve {
		string vaultId;
		uint256 physicalGold;
		uint256 tokenizedAmount;
		string lbmaCertificate;
		address custodian;
		uint256 lastAudit;
		bool isActive;
		bytes32 quantumProof;
	}

	struct RedemptionRequest {
		address requester;
		uint256 tokenAmount;
		uint256 goldAmount;
		string deliveryAddress;
		uint256 requestTime;
		bool processed;
		bytes32 requestHash;
	}

	uint256 public constant GOLD_PRECISION = 1e6;
	uint256 public totalPhysicalGold;
	uint256 public redemptionFee = 50;

	mapping(string => GoldReserve) public goldReserves;
	mapping(bytes32 => RedemptionRequest) public redemptionRequests;
	mapping(address => uint256) public userRedemptions;

	string[] public vaultIds;

	event GoldReserveAdded(string vaultId, uint256 goldAmount, address custodian);
	event GoldReserveUpdated(string vaultId, uint256 newGoldAmount);
	event TokensMinted(address to, uint256 amount, string vaultId);
	event TokensBurned(address from, uint256 amount, string vaultId);
	event RedemptionRequested(bytes32 requestHash, address requester, uint256 tokenAmount);
	event RedemptionProcessed(bytes32 requestHash, bool approved);
	event AuditCompleted(string vaultId, uint256 timestamp, bytes32 auditHash);

	constructor() ERC20("KoreGold Token", "KGOLD") {
		_grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
		_grantRole(MINTER_ROLE, msg.sender);
		_grantRole(BURNER_ROLE, msg.sender);
	}

	function addGoldReserve(
		string memory vaultId,
		uint256 physicalGold,
		string memory lbmaCertificate,
		address custodian,
		bytes32 quantumProof
	) external onlyRole(CUSTODIAN_ROLE) {
		require(bytes(vaultId).length > 0, "Invalid vault ID");
		require(physicalGold > 0, "Gold amount must be positive");
		require(custodian != address(0), "Invalid custodian address");
		require(!goldReserves[vaultId].isActive, "Vault already exists");

		goldReserves[vaultId] = GoldReserve({
			vaultId: vaultId,
			physicalGold: physicalGold,
			tokenizedAmount: 0,
			lbmaCertificate: lbmaCertificate,
			custodian: custodian,
			lastAudit: block.timestamp,
			isActive: true,
			quantumProof: quantumProof
		});

		vaultIds.push(vaultId);
		totalPhysicalGold += physicalGold;

		emit GoldReserveAdded(vaultId, physicalGold, custodian);
	}

	function mintTokens(
		address to,
		uint256 goldGrams,
		string memory vaultId
	) external onlyRole(MINTER_ROLE) nonReentrant whenNotPaused {
		require(to != address(0), "Invalid recipient");
		require(goldGrams > 0, "Gold amount must be positive");
		require(goldReserves[vaultId].isActive, "Vault not active");

		GoldReserve storage reserve = goldReserves[vaultId];
		require(reserve.physicalGold >= reserve.tokenizedAmount + goldGrams, "Insufficient gold reserves");

		uint256 tokenAmount = goldGrams * GOLD_PRECISION;
		reserve.tokenizedAmount += goldGrams;

		_mint(to, tokenAmount);
		emit TokensMinted(to, tokenAmount, vaultId);
	}

	function burnTokens(
		address from,
		uint256 tokenAmount,
		string memory vaultId
	) public onlyRole(BURNER_ROLE) nonReentrant {
		require(from != address(0), "Invalid address");
		require(tokenAmount > 0, "Token amount must be positive");
		require(goldReserves[vaultId].isActive, "Vault not active");

		uint256 goldGrams = tokenAmount / GOLD_PRECISION;
		GoldReserve storage reserve = goldReserves[vaultId];
		require(reserve.tokenizedAmount >= goldGrams, "Insufficient tokenized gold");

		reserve.tokenizedAmount -= goldGrams;
		_burn(from, tokenAmount);

		emit TokensBurned(from, tokenAmount, vaultId);
	}

	function requestRedemption(
		uint256 tokenAmount,
		string memory deliveryAddress
	) external nonReentrant whenNotPaused returns (bytes32) {
		require(tokenAmount > 0, "Token amount must be positive");
		require(balanceOf(msg.sender) >= tokenAmount, "Insufficient token balance");
		require(bytes(deliveryAddress).length > 0, "Invalid delivery address");

		uint256 goldAmount = tokenAmount / GOLD_PRECISION;
		uint256 feeAmount = (tokenAmount * redemptionFee) / 10000;
		uint256 netTokenAmount = tokenAmount - feeAmount;

		bytes32 requestHash = keccak256(abi.encodePacked(
			msg.sender,
			tokenAmount,
			deliveryAddress,
			block.timestamp
		));

		redemptionRequests[requestHash] = RedemptionRequest({
			requester: msg.sender,
			tokenAmount: netTokenAmount,
			goldAmount: goldAmount,
			deliveryAddress: deliveryAddress,
			requestTime: block.timestamp,
			processed: false,
			requestHash: requestHash
		});

		_transfer(msg.sender, address(this), tokenAmount);
		userRedemptions[msg.sender] += tokenAmount;

		emit RedemptionRequested(requestHash, msg.sender, tokenAmount);
		return requestHash;
	}

	function processRedemption(
		bytes32 requestHash,
		bool approved,
		string memory vaultId
	) external onlyRole(CUSTODIAN_ROLE) {
		RedemptionRequest storage request = redemptionRequests[requestHash];
		require(!request.processed, "Request already processed");
		require(request.requester != address(0), "Invalid request");

		request.processed = true;

		if (approved) {
			burnTokens(address(this), request.tokenAmount, vaultId);
		} else {
			_transfer(address(this), request.requester, request.tokenAmount);
		}

		userRedemptions[request.requester] -= request.tokenAmount;
		emit RedemptionProcessed(requestHash, approved);
	}

	function conductAudit(
		string memory vaultId,
		uint256 verifiedGoldAmount,
		bytes32 auditHash
	) external onlyRole(AUDITOR_ROLE) {
		require(goldReserves[vaultId].isActive, "Vault not active");

		GoldReserve storage reserve = goldReserves[vaultId];
		totalPhysicalGold = totalPhysicalGold - reserve.physicalGold + verifiedGoldAmount;
		reserve.physicalGold = verifiedGoldAmount;
		reserve.lastAudit = block.timestamp;

		emit AuditCompleted(vaultId, block.timestamp, auditHash);
		emit GoldReserveUpdated(vaultId, verifiedGoldAmount);
	}

	function getCollateralizationRatio() external view returns (uint256) {
		if (totalSupply() == 0) return 0;
		return (totalPhysicalGold * GOLD_PRECISION * 100) / totalSupply();
	}

	function getVaultInfo(string memory vaultId) external view returns (GoldReserve memory) {
		return goldReserves[vaultId];
	}

	function getAllVaultIds() external view returns (string[] memory) {
		return vaultIds;
	}

	function pause() external onlyRole(DEFAULT_ADMIN_ROLE) {
		_pause();
	}

	function unpause() external onlyRole(DEFAULT_ADMIN_ROLE) {
		_unpause();
	}

	function setRedemptionFee(uint256 newFee) external onlyRole(DEFAULT_ADMIN_ROLE) {
		require(newFee <= 1000, "Fee too high");
		redemptionFee = newFee;
	}
}