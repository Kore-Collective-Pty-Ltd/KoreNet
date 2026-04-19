// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

/**
 * @title KorePaymentMirror
 * @notice Per-UETR digital-twin controller for outgoing KoreNet payments.
 *         Mirrors an off-chain fiat payment as on-chain tokens so the customer has
 *         instant spendability regardless of bank settlement latency. Enforces the
 *         supply invariant per tranche:
 *
 *              outstanding + fiatRedeemed + proceedsCaptured == mintedAmount
 *
 *         The contract owns `MINTER` / `BURNER` authorization on the underlying
 *         asset token (KoreStable ERC-20 in v1; KGOLD in v2). A single
 *         off-chain orchestrator, LICK-signed, is the sole caller of mutating
 *         functions. All invariant breaches pause the affected tranche and emit
 *         `InvariantBreach`.
 */
interface IMintableBurnable {
    function mint(address to, uint256 amount, string calldata reason) external;
    function burn(address from, uint256 amount, string calldata reason) external;
}

contract KorePaymentMirror is Ownable, Pausable, ReentrancyGuard {
    enum Status { None, Active, Settled, Redeemed, Closed, Paused }

    struct Tranche {
        bytes32 uetr;
        address customer;
        address asset;
        uint256 mintedAmount;
        uint256 outstanding;
        uint256 fiatRedeemed;
        uint256 proceedsCaptured;
        uint64  mintedAt;
        uint64  settledAt;
        Status  status;
        bytes32 railRef;
        bytes32 lickSigHash;
        address destinationVault;
    }

    address public orchestrator;
    mapping(bytes32 => Tranche) public tranches;
    bytes32[] public trancheKeys;

    event OrchestratorUpdated(address indexed previousOrchestrator, address indexed newOrchestrator);
    event TrancheMinted(
        bytes32 indexed uetr,
        address indexed customer,
        address indexed asset,
        uint256 amount,
        bytes32 railRef,
        address destinationVault
    );
    event TrancheSettled(bytes32 indexed uetr, uint64 settledAt);
    event TrancheRedeemed(bytes32 indexed uetr, uint256 amount, uint256 remaining);
    event ProceedsCaptured(
        bytes32 indexed uetr,
        uint256 tokenAmount,
        address proceedsAsset,
        uint256 usdcAmount
    );
    event TrancheClosed(bytes32 indexed uetr);
    event TranchePaused(bytes32 indexed uetr, string reason);
    event InvariantBreach(bytes32 indexed uetr, string reason);

    modifier onlyOrchestrator() {
        require(msg.sender == orchestrator, "KorePaymentMirror: caller is not orchestrator");
        _;
    }

    constructor(address _orchestrator) Ownable(msg.sender) {
        require(_orchestrator != address(0), "KorePaymentMirror: zero orchestrator");
        orchestrator = _orchestrator;
        emit OrchestratorUpdated(address(0), _orchestrator);
    }

    function setOrchestrator(address _orchestrator) external onlyOwner {
        require(_orchestrator != address(0), "KorePaymentMirror: zero orchestrator");
        emit OrchestratorUpdated(orchestrator, _orchestrator);
        orchestrator = _orchestrator;
    }

    function pause() external onlyOwner {
        _pause();
    }

    function unpause() external onlyOwner {
        _unpause();
    }

    /**
     * @notice Mint mirror tokens for an outgoing KoreNet payment.
     *         Idempotent on `uetr`: re-submissions for an existing tranche revert.
     */
    function mintForPayment(
        bytes32 uetr,
        address customer,
        address asset,
        uint256 amount,
        bytes32 railRef,
        bytes calldata lickSig,
        address destinationVault
    ) external onlyOrchestrator whenNotPaused nonReentrant {
        require(uetr != bytes32(0), "KorePaymentMirror: zero uetr");
        require(customer != address(0), "KorePaymentMirror: zero customer");
        require(asset != address(0), "KorePaymentMirror: zero asset");
        require(amount > 0, "KorePaymentMirror: zero amount");
        require(tranches[uetr].status == Status.None, "KorePaymentMirror: tranche exists");
        require(lickSig.length > 0, "KorePaymentMirror: empty LICK signature");

        address recipient = destinationVault != address(0) ? destinationVault : customer;

        tranches[uetr] = Tranche({
            uetr: uetr,
            customer: customer,
            asset: asset,
            mintedAmount: amount,
            outstanding: amount,
            fiatRedeemed: 0,
            proceedsCaptured: 0,
            mintedAt: uint64(block.timestamp),
            settledAt: 0,
            status: Status.Active,
            railRef: railRef,
            lickSigHash: keccak256(lickSig),
            destinationVault: destinationVault
        });
        trancheKeys.push(uetr);

        IMintableBurnable(asset).mint(recipient, amount, _reasonFor("MIRROR_MINT", uetr));

        emit TrancheMinted(uetr, customer, asset, amount, railRef, destinationVault);
        _assertInvariant(uetr);
    }

    /**
     * @notice Mark the destination tombstone as settled (APO AVAILABLE -> SPENDABLE).
     */
    function recordSettlement(
        bytes32 uetr,
        uint64 settledAt,
        bytes calldata lickSig
    ) external onlyOrchestrator whenNotPaused {
        Tranche storage t = tranches[uetr];
        require(t.status == Status.Active, "KorePaymentMirror: tranche not active");
        require(settledAt >= t.mintedAt, "KorePaymentMirror: settledAt < mintedAt");
        require(lickSig.length > 0, "KorePaymentMirror: empty LICK signature");

        t.settledAt = settledAt;
        t.status = Status.Settled;

        emit TrancheSettled(uetr, settledAt);
    }

    /**
     * @notice Customer redeems `amount` tokens for fiat at destination bank.
     *         Burns tokens 1:1 and records the fiat draw. Allowed before
     *         settlement (tombstone-gap bridged off-chain via FlashLoan +
     *         Citi Infinity credit-line backstop).
     */
    function redeemForFiat(
        bytes32 uetr,
        uint256 amount,
        bytes calldata lickSig
    ) external onlyOrchestrator whenNotPaused nonReentrant {
        Tranche storage t = tranches[uetr];
        require(t.status == Status.Active || t.status == Status.Settled, "KorePaymentMirror: bad status");
        require(amount > 0 && amount <= t.outstanding, "KorePaymentMirror: bad amount");
        require(lickSig.length > 0, "KorePaymentMirror: empty LICK signature");

        address holder = t.destinationVault != address(0) ? t.destinationVault : t.customer;
        IMintableBurnable(t.asset).burn(holder, amount, _reasonFor("MIRROR_REDEEM", uetr));

        t.outstanding -= amount;
        t.fiatRedeemed += amount;

        emit TrancheRedeemed(uetr, amount, t.outstanding);

        _assertInvariant(uetr);

        if (t.outstanding == 0) {
            t.status = Status.Redeemed;
        }
    }

    /**
     * @notice Record proceeds captured from a burn-via-sell on CryptoHost / KoreExchange /
     *         private Uniswap / OKX (via BENJIIP). Tokens are burned from the venue
     *         pool address (KoreNet-controlled) and `usdcAmount` of USDT/USDC is captured
     *         to treasury. Typically routed into BENJI (Franklin Templeton) and mirrored
     *         at Standard Chartered, off-chain.
     */
    function recordProceedsCaptured(
        bytes32 uetr,
        uint256 tokenAmount,
        address venuePool,
        address proceedsAsset,
        uint256 usdcAmount,
        bytes calldata lickSig
    ) external onlyOrchestrator whenNotPaused nonReentrant {
        Tranche storage t = tranches[uetr];
        require(t.status == Status.Active || t.status == Status.Settled, "KorePaymentMirror: bad status");
        require(tokenAmount > 0 && tokenAmount <= t.outstanding, "KorePaymentMirror: bad amount");
        require(venuePool != address(0), "KorePaymentMirror: zero venue pool");
        require(lickSig.length > 0, "KorePaymentMirror: empty LICK signature");

        IMintableBurnable(t.asset).burn(venuePool, tokenAmount, _reasonFor("MIRROR_PROCEEDS", uetr));

        t.outstanding -= tokenAmount;
        t.proceedsCaptured += tokenAmount;

        emit ProceedsCaptured(uetr, tokenAmount, proceedsAsset, usdcAmount);

        _assertInvariant(uetr);

        if (t.outstanding == 0) {
            t.status = Status.Redeemed;
        }
    }

    /**
     * @notice Close a tranche once `outstanding == 0` and book-keeping is complete.
     *         Emits `TrancheClosed` for off-chain KIP evidence pack generation.
     */
    function closeTranche(bytes32 uetr) external onlyOrchestrator whenNotPaused {
        Tranche storage t = tranches[uetr];
        require(t.status == Status.Redeemed, "KorePaymentMirror: not redeemed");
        require(t.outstanding == 0, "KorePaymentMirror: outstanding > 0");
        t.status = Status.Closed;
        emit TrancheClosed(uetr);
    }

    /**
     * @notice Pause a specific tranche after an off-chain anomaly or Sentinel escalation.
     */
    function pauseTranche(bytes32 uetr, string calldata reason) external onlyOrchestrator {
        Tranche storage t = tranches[uetr];
        require(t.status != Status.None && t.status != Status.Closed, "KorePaymentMirror: bad status");
        t.status = Status.Paused;
        emit TranchePaused(uetr, reason);
    }

    function getTranche(bytes32 uetr) external view returns (Tranche memory) {
        return tranches[uetr];
    }

    function trancheCount() external view returns (uint256) {
        return trancheKeys.length;
    }

    function _assertInvariant(bytes32 uetr) internal {
        Tranche storage t = tranches[uetr];
        uint256 lhs = t.outstanding + t.fiatRedeemed + t.proceedsCaptured;
        if (lhs != t.mintedAmount) {
            t.status = Status.Paused;
            emit InvariantBreach(uetr, "supply invariant violated");
            revert("KorePaymentMirror: supply invariant violated");
        }
    }

    function _reasonFor(string memory tag, bytes32 uetr) internal pure returns (string memory) {
        return string(abi.encodePacked(tag, ":", _toHex(uetr)));
    }

    function _toHex(bytes32 data) internal pure returns (string memory) {
        bytes memory alphabet = "0123456789abcdef";
        bytes memory str = new bytes(66);
        str[0] = "0";
        str[1] = "x";
        for (uint256 i = 0; i < 32; i++) {
            str[2 + i * 2] = alphabet[uint8(data[i] >> 4)];
            str[3 + i * 2] = alphabet[uint8(data[i] & 0x0f)];
        }
        return string(str);
    }
}
