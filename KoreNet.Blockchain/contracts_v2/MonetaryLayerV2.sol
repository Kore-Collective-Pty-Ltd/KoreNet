// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

/**
 * @title MonetaryLayerV2 — Sovereign Monetary Policy Controller
 *
 * @notice Central controller for the KoreNet monetary hierarchy.
 *
 *   M0: Sovereign base-money reserve (tracked on-chain as m0SovereignReserves).
 *       Seeded from the chain genesis allocation.  Never tokenised directly;
 *       represents the "backing" floor of the system.
 *
 *   M1: Transactional money — KoreStableV2 (KUSDv2, 6 dec).
 *       Can only be minted when m1TotalMinted + amount ≤ m0SovereignReserves
 *       × reserveRatioBps / 10 000.  Burn cycles retire M1 and credit the
 *       retired amount back to the M0 sovereign reserves (contraction).
 *
 * BURN CYCLE
 *   burnCycle() burns a KUSDv2 balance held by `from` and increments
 *   m0SovereignReserves by the same nominal amount, preserving the
 *   monetary-base identity:
 *
 *       M0_reserves(t+1) = M0_reserves(t) + burned_amount * burnCreditBps/10_000
 *       M1_circulating(t+1) = M1_circulating(t) - burned_amount
 *
 *   This models the standard OMO contraction: the central bank retires
 *   demand instruments and re-absorbs base money.
 *
 * GENESIS
 *   seedGenesis() must be called exactly once (genesis lock) by the
 *   POLICY_ADMIN_ROLE holder.  It sets the initial M0 sovereign reserve
 *   and emits GenesisReserveSeeded.  Subsequent M1 minting is bounded by
 *   the reserve-ratio invariant against that seeded base.
 *
 * ROLES
 *   POLICY_ADMIN_ROLE    — change reserve ratio, pause/unpause, seed genesis
 *   OPERATOR_ROLE        — mint M1, execute burn cycles
 *   DEFAULT_ADMIN_ROLE   — grant / revoke all roles
 */
interface IKoreStableV2 {
    function mint(address to, uint256 amount, string calldata reason) external;
    function burn(address from, uint256 amount, string calldata reason) external;
    function totalSupply() external view returns (uint256);
    function balanceOf(address account) external view returns (uint256);
    function grantRole(bytes32 role, address account) external;
}

contract MonetaryLayerV2 is AccessControl, Pausable, ReentrancyGuard {

    // ---------------------------------------------------------------
    // Roles
    // ---------------------------------------------------------------

    bytes32 public constant POLICY_ADMIN_ROLE = keccak256("POLICY_ADMIN_ROLE");
    bytes32 public constant OPERATOR_ROLE     = keccak256("OPERATOR_ROLE");

    // ---------------------------------------------------------------
    // M1 token reference
    // ---------------------------------------------------------------

    IKoreStableV2 public immutable m1Token;        // KoreStableV2

    // ---------------------------------------------------------------
    // M0 sovereign state
    // ---------------------------------------------------------------

    /// @notice M0 sovereign-reserve balance in KUSDv2 6-decimal units.
    uint256 public m0SovereignReserves;

    /// @notice Cumulative M1 minted (never decremented — see m1TotalBurned).
    uint256 public m1TotalMinted;

    /// @notice Cumulative M1 retired via burn cycles.
    uint256 public m1TotalBurned;

    /// @notice Reserve ratio in basis points (10 000 = 1 : 1 fully-backed).
    ///         Default 10 000.  Lower values allow fractional expansion;
    ///         values above 10 000 impose super-reserve requirements.
    uint256 public reserveRatioBps;

    /// @notice Fraction of each burn credited back to M0 reserves, in basis
    ///         points. 10 000 = 1 : 1 — every burned amount is fully credited
    ///         back to reserves, keeping issuance supply-neutral.  Lowering it
    ///         below 10 000 makes burns net-deflationary.  This is the
    ///         contract-enforced burn-mint policy, set at genesis.
    uint256 public burnCreditBps;

    /// @notice Genesis seeding has been completed — immutable once set.
    bool public genesisSeedComplete;

    /// @notice Genesis M0 amount (for audit / whitepaper citation).
    uint256 public genesisM0Amount;

    /// @notice Timestamp of genesis seed.
    uint256 public genesisTimestamp;

    // ---------------------------------------------------------------
    // Burn-cycle ledger
    // ---------------------------------------------------------------

    struct BurnCycleRecord {
        uint256 cycleId;
        address initiator;
        address burnedFrom;
        uint256 amountBurned;        // 6-dec units
        uint256 m0CreditApplied;     // same nominal (1 : 1 credit)
        uint256 m0ReservesAfter;
        uint256 m1CirculatingAfter;
        uint256 blockNumber;
        uint256 timestamp;
        string  reason;
    }

    uint256 public totalBurnCycles;
    mapping(uint256 => BurnCycleRecord) public burnCycles;

    // ---------------------------------------------------------------
    // Mint ledger
    // ---------------------------------------------------------------

    struct MintRecord {
        uint256 mintId;
        address initiator;
        address mintedTo;
        uint256 amountMinted;
        uint256 m0ReservesAtMint;
        uint256 reserveRatioBpsAtMint;
        uint256 blockNumber;
        uint256 timestamp;
        string  reason;
    }

    uint256 public totalMintOperations;
    mapping(uint256 => MintRecord) public mintRecords;

    // ---------------------------------------------------------------
    // Events
    // ---------------------------------------------------------------

    event GenesisReserveSeeded(
        uint256 indexed timestamp,
        uint256 m0Amount,
        address seededBy
    );

    event M1Minted(
        uint256 indexed mintId,
        address indexed to,
        uint256 amount,
        uint256 m0ReservesAtMint,
        uint256 reserveRatioBps,
        string  reason
    );

    event M1BurnCycleExecuted(
        uint256 indexed cycleId,
        address indexed burnedFrom,
        uint256 amountBurned,
        uint256 m0CreditApplied,
        uint256 m0ReservesAfter,
        uint256 m1CirculatingAfter,
        string  reason
    );

    event ReserveRatioUpdated(
        uint256 oldBps,
        uint256 newBps,
        address updatedBy
    );

    event BurnCreditRatioUpdated(
        uint256 oldBps,
        uint256 newBps,
        address updatedBy
    );

    event M0ReservesAdjusted(
        uint256 oldReserves,
        uint256 newReserves,
        string  adjustmentType,
        address adjustedBy
    );

    // ---------------------------------------------------------------
    // Constructor
    // ---------------------------------------------------------------

    constructor(address admin, address m1TokenAddress) {
        require(admin          != address(0), "MPv2: admin=0");
        require(m1TokenAddress != address(0), "MPv2: m1Token=0");

        m1Token        = IKoreStableV2(m1TokenAddress);
        reserveRatioBps = 10_000;   // 1 : 1 fully-backed at genesis
        burnCreditBps   = 10_000;   // 1 : 1 supply-neutral mint-against-burn at genesis

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(POLICY_ADMIN_ROLE,  admin);
        _grantRole(OPERATOR_ROLE,      admin);
    }

    // ---------------------------------------------------------------
    // Genesis seeding
    // ---------------------------------------------------------------

    /**
     * @notice Seed the sovereign M0 reserve from the chain genesis allocation.
     *         May be called ONCE only.  Emits GenesisReserveSeeded.
     *
     * @param m0Amount   Total M0 sovereign base-money in 6-decimal units
     *                   matching the genesis block alloc for this chain.
     */
    function seedGenesis(uint256 m0Amount)
        external
        onlyRole(POLICY_ADMIN_ROLE)
        whenNotPaused
    {
        require(!genesisSeedComplete, "MPv2: genesis already seeded");
        require(m0Amount > 0,         "MPv2: m0Amount=0");

        genesisSeedComplete    = true;
        genesisM0Amount        = m0Amount;
        genesisTimestamp       = block.timestamp;
        m0SovereignReserves    = m0Amount;

        emit GenesisReserveSeeded(block.timestamp, m0Amount, msg.sender);
    }

    // ---------------------------------------------------------------
    // M1 minting
    // ---------------------------------------------------------------

    /**
     * @notice Mint KUSDv2 (M1) to `to`.
     *         Reverts if the post-mint M1 supply would exceed the
     *         reserve-ratio ceiling against M0.
     *
     * @param to        Recipient of newly minted M1.
     * @param amount    Amount in 6-decimal KUSDv2 units.
     * @param reason    Human-readable reason (audit trail).
     */
    function mintM1(
        address to,
        uint256 amount,
        string calldata reason
    )
        external
        onlyRole(OPERATOR_ROLE)
        whenNotPaused
        nonReentrant
    {
        require(genesisSeedComplete, "MPv2: genesis not seeded");
        require(to     != address(0), "MPv2: to=0");
        require(amount > 0,           "MPv2: amount=0");

        // Reserve-ratio invariant:
        //   (m1TotalMinted - m1TotalBurned + amount) * 10_000 ≤ m0SovereignReserves * reserveRatioBps
        uint256 newM1Circulating = m1Circulating() + amount;
        require(
            newM1Circulating * 10_000 <= m0SovereignReserves * reserveRatioBps,
            "MPv2: reserve-ratio ceiling breach"
        );

        totalMintOperations++;
        uint256 mintId = totalMintOperations;

        m1TotalMinted += amount;

        mintRecords[mintId] = MintRecord({
            mintId:                mintId,
            initiator:             msg.sender,
            mintedTo:              to,
            amountMinted:          amount,
            m0ReservesAtMint:      m0SovereignReserves,
            reserveRatioBpsAtMint: reserveRatioBps,
            blockNumber:           block.number,
            timestamp:             block.timestamp,
            reason:                reason
        });

        m1Token.mint(to, amount, reason);

        emit M1Minted(mintId, to, amount, m0SovereignReserves, reserveRatioBps, reason);
    }

    // ---------------------------------------------------------------
    // Burn cycle — M1 retires, M0 absorbs
    // ---------------------------------------------------------------

    /**
     * @notice Execute a burn cycle: retire `amount` of M1 from `from` and
     *         credit `amount * burnCreditBps / 10_000` back to M0 sovereign
     *         reserves (1 : 1 supply-neutral policy at genesis; any uncredited
     *         remainder is permanently retired if the ratio is lowered).
     *
     *         M1 must already be approved or the caller must be the token
     *         controller — since this contract holds CONTROLLER_ROLE on
     *         KoreStableV2, the burn is forceable by OPERATOR_ROLE holders.
     *
     * @param from    Address whose M1 balance is being retired.
     * @param amount  Amount in 6-decimal KUSDv2 units.
     * @param reason  Human-readable reason (audit trail).
     */
    function burnCycle(
        address from,
        uint256 amount,
        string calldata reason
    )
        external
        onlyRole(OPERATOR_ROLE)
        whenNotPaused
        nonReentrant
    {
        require(genesisSeedComplete, "MPv2: genesis not seeded");
        require(from   != address(0), "MPv2: from=0");
        require(amount > 0,           "MPv2: amount=0");
        require(m1TotalMinted >= m1TotalBurned + amount, "MPv2: burn exceeds minted supply");

        uint256 prevM0 = m0SovereignReserves;

        // burnCreditBps of the burn is credited to M0 reserves; at the 1 : 1
        // genesis policy the full amount is recredited (supply-neutral).
        uint256 credit = (amount * burnCreditBps) / 10_000;

        m1TotalBurned       += amount;
        m0SovereignReserves += credit;

        totalBurnCycles++;
        uint256 cycleId = totalBurnCycles;

        burnCycles[cycleId] = BurnCycleRecord({
            cycleId:             cycleId,
            initiator:           msg.sender,
            burnedFrom:          from,
            amountBurned:        amount,
            m0CreditApplied:     credit,
            m0ReservesAfter:     m0SovereignReserves,
            m1CirculatingAfter:  m1Circulating(),
            blockNumber:         block.number,
            timestamp:           block.timestamp,
            reason:              reason
        });

        m1Token.burn(from, amount, reason);

        emit M1BurnCycleExecuted(
            cycleId,
            from,
            amount,
            amount,
            m0SovereignReserves,
            m1Circulating(),
            reason
        );
        emit M0ReservesAdjusted(prevM0, m0SovereignReserves, "BURN_CYCLE_CREDIT", msg.sender);
    }

    // ---------------------------------------------------------------
    // Policy governance
    // ---------------------------------------------------------------

    /**
     * @notice Update the reserve ratio.
     * @param newBps  New basis-point value (e.g. 10 000 = 1 : 1, 5 000 = 2 : 1).
     *                Must be ≥ 1 000 (10 %) to prevent unlimited expansion.
     */
    function setReserveRatio(uint256 newBps)
        external
        onlyRole(POLICY_ADMIN_ROLE)
    {
        require(newBps >= 1_000,  "MPv2: ratio below 10%");
        require(newBps <= 100_000, "MPv2: ratio above 10x");
        uint256 old = reserveRatioBps;
        reserveRatioBps = newBps;
        emit ReserveRatioUpdated(old, newBps, msg.sender);
    }

    /**
     * @notice Update the burn-credit ratio — the fraction of each burn that
     *         may be re-minted via the M0 credit. 5 000 = 0.5 : 1.
     * @param newBps  Must be ≤ 10 000 — a burn can never credit MORE than was
     *                burned (that would be inflationary by construction).
     */
    function setBurnCreditRatio(uint256 newBps)
        external
        onlyRole(POLICY_ADMIN_ROLE)
    {
        require(newBps <= 10_000, "MPv2: burn credit >1:1 is inflationary");
        uint256 old = burnCreditBps;
        burnCreditBps = newBps;
        emit BurnCreditRatioUpdated(old, newBps, msg.sender);
    }

    /**
     * @notice Direct M0 reserve adjustment (e.g. inter-bank settlement credit,
     *         SARB reserve deposit, cross-chain bridge settlement).
     *         Does NOT mint any M1 — pure accounting on the reserve layer.
     */
    function adjustM0Reserves(uint256 newReserveAmount, string calldata adjustmentType)
        external
        onlyRole(POLICY_ADMIN_ROLE)
        whenNotPaused
    {
        require(newReserveAmount > 0, "MPv2: reserves=0");
        uint256 old = m0SovereignReserves;
        m0SovereignReserves = newReserveAmount;
        emit M0ReservesAdjusted(old, newReserveAmount, adjustmentType, msg.sender);
    }

    // ---------------------------------------------------------------
    // Pause
    // ---------------------------------------------------------------

    function pause()   external onlyRole(POLICY_ADMIN_ROLE) { _pause(); }
    function unpause() external onlyRole(POLICY_ADMIN_ROLE) { _unpause(); }

    // ---------------------------------------------------------------
    // Views
    // ---------------------------------------------------------------

    /// @notice M1 circulating supply = minted - burned (6-dec units).
    function m1Circulating() public view returns (uint256) {
        return m1TotalMinted - m1TotalBurned;
    }

    /// @notice Maximum additional M1 that can be minted under current ratio.
    function m1MintableHeadroom() public view returns (uint256) {
        uint256 ceiling = (m0SovereignReserves * reserveRatioBps) / 10_000;
        uint256 current = m1Circulating();
        return ceiling > current ? ceiling - current : 0;
    }

    /// @notice Reserve coverage ratio in basis points (m0 / m1_circulating × 10 000).
    ///         Returns type(uint256).max when M1 circulating is zero.
    function reserveCoverage() public view returns (uint256) {
        uint256 circ = m1Circulating();
        if (circ == 0) return type(uint256).max;
        return (m0SovereignReserves * 10_000) / circ;
    }

    /// @notice Snapshot of the full monetary policy state.
    function policyState() external view returns (
        bool    _genesisSeedComplete,
        uint256 _genesisM0Amount,
        uint256 _genesisTimestamp,
        uint256 _m0SovereignReserves,
        uint256 _m1Circulating,
        uint256 _m1TotalMinted,
        uint256 _m1TotalBurned,
        uint256 _reserveRatioBps,
        uint256 _m1MintableHeadroom,
        uint256 _reserveCoverage,
        uint256 _totalBurnCycles,
        uint256 _totalMintOperations
    ) {
        return (
            genesisSeedComplete,
            genesisM0Amount,
            genesisTimestamp,
            m0SovereignReserves,
            m1Circulating(),
            m1TotalMinted,
            m1TotalBurned,
            reserveRatioBps,
            m1MintableHeadroom(),
            reserveCoverage(),
            totalBurnCycles,
            totalMintOperations
        );
    }

    /// @notice Retrieve the latest N burn cycle records (descending).
    function getRecentBurnCycles(uint256 count)
        external
        view
        returns (BurnCycleRecord[] memory records)
    {
        uint256 total = totalBurnCycles;
        uint256 n     = count > total ? total : count;
        records = new BurnCycleRecord[](n);
        for (uint256 i = 0; i < n; i++) {
            records[i] = burnCycles[total - i];
        }
    }

    /// @notice Retrieve the latest N mint records (descending).
    function getRecentMintRecords(uint256 count)
        external
        view
        returns (MintRecord[] memory records)
    {
        uint256 total = totalMintOperations;
        uint256 n     = count > total ? total : count;
        records = new MintRecord[](n);
        for (uint256 i = 0; i < n; i++) {
            records[i] = mintRecords[total - i];
        }
    }
}
