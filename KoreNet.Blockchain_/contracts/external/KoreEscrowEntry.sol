// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IOracle {
	function isTrustedSigner(address signer) external view returns (bool);
}

contract KoreEscrow {
	address public admin;
	address public oracle;

	struct Escrow {
		address payer;
		address beneficiary;
		uint256 amount;
		bytes32 koreId;
		bytes32 blockRoot;
		bool released;
		bool disputed;
		uint256 createdAt;
		uint256 releaseAfter;
		address token;
		string settlementRef;
	}

	mapping(bytes32 => Escrow) public escrows;
	mapping(address => bool) public authorizedPayers;

	event EscrowCreated(bytes32 indexed koreId, address indexed payer, address indexed beneficiary, uint256 amount, bytes32 blockRoot, uint256 releaseAfter);
	event EscrowReleased(bytes32 indexed koreId, address indexed beneficiary, uint256 amount, string settlementRef);
	event EscrowRefunded(bytes32 indexed koreId, address indexed payer, uint256 amount, string reason);
	event EscrowDisputed(bytes32 indexed koreId, address indexed disputer, string reason);
	event OracleUpdated(address indexed newOracle);
	event PayerAuthorized(address indexed payer, bool authorized);
	event EmergencyPause(bool paused);

	bool public paused = false;
	uint256 public constant MIN_ESCROW_AMOUNT = 0.001 ether;
	uint256 public constant MAX_TIMELOCK_DURATION = 30 days;

	modifier onlyAdmin() {
		require(msg.sender == admin, "KoreEscrow: only admin");
		_;
	}

	modifier onlyOracle() {
		require(msg.sender == oracle, "KoreEscrow: only oracle");
		_;
	}

	modifier onlyAuthorizedPayer() {
		require(authorizedPayers[msg.sender] || msg.sender == admin, "KoreEscrow: unauthorized payer");
		_;
	}

	modifier whenNotPaused() {
		require(!paused, "KoreEscrow: contract paused");
		_;
	}

	modifier validKoreId(bytes32 koreId) {
		require(koreId != bytes32(0), "KoreEscrow: invalid koreId");
		_;
	}

	constructor(address _admin, address _oracle) {
		require(_admin != address(0), "KoreEscrow: invalid admin");
		require(_oracle != address(0), "KoreEscrow: invalid oracle");

		admin = _admin;
		oracle = _oracle;
		authorizedPayers[_admin] = true;

		emit OracleUpdated(_oracle);
		emit PayerAuthorized(_admin, true);
	}

	function setOracle(address _oracle) external onlyAdmin {
		require(_oracle != address(0), "KoreEscrow: invalid oracle");
		oracle = _oracle;
		emit OracleUpdated(_oracle);
	}

	function setAuthorizedPayer(address payer, bool authorized) external onlyAdmin {
		require(payer != address(0), "KoreEscrow: invalid payer");
		authorizedPayers[payer] = authorized;
		emit PayerAuthorized(payer, authorized);
	}

	function setPaused(bool _paused) external onlyAdmin {
		paused = _paused;
		emit EmergencyPause(_paused);
	}

	function createEscrow(bytes32 koreId, bytes32 blockRoot, address beneficiary, uint256 releaseAfter)
		external
		payable
		onlyAuthorizedPayer
		whenNotPaused
		validKoreId(koreId)
	{
		require(escrows[koreId].createdAt == 0, "KoreEscrow: escrow exists");
		require(msg.value >= MIN_ESCROW_AMOUNT, "KoreEscrow: amount too low");
		require(beneficiary != address(0), "KoreEscrow: invalid beneficiary");
		require(releaseAfter <= block.timestamp + MAX_TIMELOCK_DURATION, "KoreEscrow: timelock too long");
		require(releaseAfter > block.timestamp, "KoreEscrow: invalid timelock");

		Escrow storage e = escrows[koreId];
		e.payer = msg.sender;
		e.beneficiary = beneficiary;
		e.amount = msg.value;
		e.koreId = koreId;
		e.blockRoot = blockRoot;
		e.released = false;
		e.disputed = false;
		e.createdAt = block.timestamp;
		e.releaseAfter = releaseAfter;
		e.token = address(0);
		e.settlementRef = "";

		emit EscrowCreated(koreId, msg.sender, beneficiary, msg.value, blockRoot, releaseAfter);
	}

	function confirmSettlement(bytes32 koreId, string calldata settlementRef, bytes32)
		external
		onlyOracle
		whenNotPaused
		validKoreId(koreId)
	{
		Escrow storage e = escrows[koreId];
		require(e.createdAt != 0, "KoreEscrow: no escrow");
		require(!e.released, "KoreEscrow: already released");
		require(!e.disputed, "KoreEscrow: disputed");
		require(bytes(settlementRef).length > 0, "KoreEscrow: invalid settlement ref");

		e.settlementRef = settlementRef;
		_release(e, koreId);
	}

	function _release(Escrow storage e, bytes32 koreId) internal {
		e.released = true;
		uint256 amount = e.amount;
		address beneficiary = e.beneficiary;
		string memory settlementRef = e.settlementRef;
		e.amount = 0;
		(bool success, ) = beneficiary.call{value: amount}("");
		require(success, "KoreEscrow: transfer failed");
		emit EscrowReleased(koreId, beneficiary, amount, settlementRef);
	}

	function raiseDispute(bytes32 koreId, string calldata reason) external validKoreId(koreId) {
		Escrow storage e = escrows[koreId];
		require(e.createdAt != 0, "KoreEscrow: no escrow");
		require(!e.released, "KoreEscrow: already released");
		require(msg.sender == e.payer || msg.sender == e.beneficiary, "KoreEscrow: unauthorized");
		e.disputed = true;
		emit EscrowDisputed(koreId, msg.sender, reason);
	}

	function adminRefund(bytes32 koreId, string calldata reason) external onlyAdmin validKoreId(koreId) {
		Escrow storage e = escrows[koreId];
		require(e.createdAt != 0, "KoreEscrow: no escrow");
		require(!e.released, "KoreEscrow: already released");
		uint256 amount = e.amount;
		address payer = e.payer;
		e.amount = 0;
		e.released = true;
		(bool success, ) = payer.call{value: amount}("");
		require(success, "KoreEscrow: refund failed");
		emit EscrowRefunded(koreId, payer, amount, reason);
	}

	function reclaimAfterTimeout(bytes32 koreId) external validKoreId(koreId) {
		Escrow storage e = escrows[koreId];
		require(e.createdAt != 0, "KoreEscrow: no escrow");
		require(!e.released, "KoreEscrow: already released");
		require(block.timestamp >= e.releaseAfter, "KoreEscrow: too early");
		require(msg.sender == e.payer, "KoreEscrow: only payer");
		uint256 amount = e.amount;
		e.amount = 0;
		e.released = true;
		(bool success, ) = e.payer.call{value: amount}("");
		require(success, "KoreEscrow: reclaim failed");
		emit EscrowRefunded(koreId, e.payer, amount, "Timelock expired");
	}

	function adminWithdraw(bytes32 koreId, address to, string calldata reason) external onlyAdmin validKoreId(koreId) {
		require(to != address(0), "KoreEscrow: invalid recipient");
		Escrow storage e = escrows[koreId];
		require(e.createdAt != 0, "KoreEscrow: no escrow");
		require(!e.released, "KoreEscrow: already released");
		uint256 amount = e.amount;
		e.amount = 0;
		e.released = true;
		(bool success, ) = to.call{value: amount}("");
		require(success, "KoreEscrow: withdraw failed");
		emit EscrowRefunded(koreId, to, amount, reason);
	}

	function getEscrow(bytes32 koreId) external view returns (Escrow memory) {
		return escrows[koreId];
	}

	function escrowExists(bytes32 koreId) external view returns (bool) {
		return escrows[koreId].createdAt != 0;
	}

	function getContractBalance() external view returns (uint256) {
		return address(this).balance;
	}

	function getEscrowStatus(bytes32 koreId) external view returns (string memory status) {
		Escrow memory e = escrows[koreId];
		if (e.createdAt == 0) {
			return "NOT_FOUND";
		}
		if (e.released) {
			return "RELEASED";
		}
		if (e.disputed) {
			return "DISPUTED";
		}
		if (block.timestamp >= e.releaseAfter) {
			return "TIMEOUT_READY";
		}
		return "ACTIVE";
	}

	receive() external payable {}
	fallback() external payable {}
}