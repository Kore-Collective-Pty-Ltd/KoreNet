// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

import "./ReserveAttestationRegistry.sol";

/**
 * @dev Minimal mint/burn interface that MonetaryLayerV2 drives.
 *      Both KoreStable (M1) and KoreSovereignCoin (M2) are expected to
 *      authorize this controller as a minter/burner.
 */
interface IControllableToken {
    function mint(
        address to,
        uint256 amount,
        string memory reason
    ) external;

    function burn(
        address from,
        uint256 amount,
        string memory reason
    ) external;

    function totalSupply() external view returns (uint256);

    function decimals() external view returns (uint8);
}

/**
 * @title MonetaryLayerV2 — KoreNet New Monetary Layer (NML)
 * @notice Bi-layer monetary controller enforcing the M1/M2 relationship:
 *           - M1 (KoreStable v2) is the transactional layer. Backed 1:1 by
 *             USD-6 attested reserves in ReserveAttestationRegistry.
 *           - M2 (KoreSovereign v2) is the sovereign reserve layer. Minted
 *             only against the residual reserve (totalAttestedValue - M1).
 *
 *         Invariants enforced on-chain:
 *           I1: outstandingM1 <= totalActiveReserveUsd6
 *           I2: outstandingM1 + outstandingM2Reserved <= totalActiveReserveUsd6
 *
 *         All M1/M2 mint and burn operations must flow through this
 *         controller so reserve backing is monotonically maintained.
 *
 *         Burn-cycle semantics for M1 are explicit: a burn releases an
 *         equal USD-6 of reserve capacity back to both M1 and M2 mint
 *         quotas — i.e. it is non-destructive accounting, not a sink.
 */
contract MonetaryLayerV2 is AccessControl, Pausable, ReentrancyGuard {
    bytes32 public constant TREASURY_ROLE = keccak256("TREASURY_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    IControllableToken public immutable m1; // KoreStable v2
    IControllableToken public immutable m2; // KoreSovereign v2
    ReserveAttestationRegistry public immutable reserves;

    /// @notice outstanding M1 principal tracked by the controller (USD-6).
    uint256 public outstandingM1Usd6;

    /// @notice outstanding M2 reserved against the monetary layer (USD-6).
    uint256 public outstandingM2Usd6;

    /// @notice basis-points over-collateralization required before M1 mint.
    ///         e.g. 10500 = 105% (5% over-collateral buffer).
    uint16 public collateralizationBps;

    event M1Minted(
        address indexed to,
        uint256 amountUsd6,
        uint256 outstandingM1Usd6,
        string reason
    );
    event M1Burned(
        address indexed from,
        uint256 amountUsd6,
        uint256 outstandingM1Usd6,
        string reason
    );
    event M2Minted(
        address indexed to,
        uint256 amountUsd6,
        uint256 outstandingM2Usd6,
        string reason
    );
    event M2Burned(
        address indexed from,
        uint256 amountUsd6,
        uint256 outstandingM2Usd6,
        string reason
    );
    event CollateralizationUpdated(uint16 oldBps, uint16 newBps);

    constructor(
        address admin,
        IControllableToken m1Token,
        IControllableToken m2Token,
        ReserveAttestationRegistry reserveRegistry,
        uint16 initialCollateralizationBps
    ) {
        require(admin != address(0), "MonetaryLayerV2: admin=0");
        require(address(m1Token) != address(0), "MonetaryLayerV2: m1=0");
        require(address(m2Token) != address(0), "MonetaryLayerV2: m2=0");
        require(
            address(reserveRegistry) != address(0),
            "MonetaryLayerV2: reserves=0"
        );
        require(
            initialCollateralizationBps >= 10000,
            "MonetaryLayerV2: collateralization<100%"
        );

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(TREASURY_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);

        m1 = m1Token;
        m2 = m2Token;
        reserves = reserveRegistry;
        collateralizationBps = initialCollateralizationBps;
    }

    // ------------------------------------------------------------------
    // Governance
    // ------------------------------------------------------------------

    function setCollateralizationBps(uint16 newBps)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(newBps >= 10000, "MonetaryLayerV2: <100%");
        emit CollateralizationUpdated(collateralizationBps, newBps);
        collateralizationBps = newBps;
    }

    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }

    // ------------------------------------------------------------------
    // M1 (transactional) mint / burn
    // ------------------------------------------------------------------

    function mintM1(
        address to,
        uint256 amountUsd6,
        string calldata reason
    ) external whenNotPaused nonReentrant onlyRole(TREASURY_ROLE) {
        require(to != address(0), "MonetaryLayerV2: to=0");
        require(amountUsd6 > 0, "MonetaryLayerV2: amount=0");

        uint256 requiredReserveUsd6 = _applyCollateralBps(
            outstandingM1Usd6 + amountUsd6 + outstandingM2Usd6
        );
        require(
            requiredReserveUsd6 <= reserves.totalActiveValueUsd6(),
            "MonetaryLayerV2: insufficient reserve for M1 mint"
        );

        outstandingM1Usd6 += amountUsd6;
        m1.mint(to, _toTokenUnits(m1, amountUsd6), reason);
        emit M1Minted(to, amountUsd6, outstandingM1Usd6, reason);
    }

    function burnM1(
        address from,
        uint256 amountUsd6,
        string calldata reason
    ) external whenNotPaused nonReentrant onlyRole(TREASURY_ROLE) {
        require(from != address(0), "MonetaryLayerV2: from=0");
        require(amountUsd6 > 0, "MonetaryLayerV2: amount=0");
        require(
            amountUsd6 <= outstandingM1Usd6,
            "MonetaryLayerV2: burn exceeds outstanding M1"
        );

        outstandingM1Usd6 -= amountUsd6;
        m1.burn(from, _toTokenUnits(m1, amountUsd6), reason);
        emit M1Burned(from, amountUsd6, outstandingM1Usd6, reason);
    }

    // ------------------------------------------------------------------
    // M2 (sovereign reserve) mint / burn
    // ------------------------------------------------------------------

    function mintM2(
        address to,
        uint256 amountUsd6,
        string calldata reason
    ) external whenNotPaused nonReentrant onlyRole(TREASURY_ROLE) {
        require(to != address(0), "MonetaryLayerV2: to=0");
        require(amountUsd6 > 0, "MonetaryLayerV2: amount=0");

        uint256 requiredReserveUsd6 = _applyCollateralBps(
            outstandingM1Usd6 + outstandingM2Usd6 + amountUsd6
        );
        require(
            requiredReserveUsd6 <= reserves.totalActiveValueUsd6(),
            "MonetaryLayerV2: insufficient reserve for M2 mint"
        );

        outstandingM2Usd6 += amountUsd6;
        m2.mint(to, _toTokenUnits(m2, amountUsd6), reason);
        emit M2Minted(to, amountUsd6, outstandingM2Usd6, reason);
    }

    function burnM2(
        address from,
        uint256 amountUsd6,
        string calldata reason
    ) external whenNotPaused nonReentrant onlyRole(TREASURY_ROLE) {
        require(from != address(0), "MonetaryLayerV2: from=0");
        require(amountUsd6 > 0, "MonetaryLayerV2: amount=0");
        require(
            amountUsd6 <= outstandingM2Usd6,
            "MonetaryLayerV2: burn exceeds outstanding M2"
        );

        outstandingM2Usd6 -= amountUsd6;
        m2.burn(from, _toTokenUnits(m2, amountUsd6), reason);
        emit M2Burned(from, amountUsd6, outstandingM2Usd6, reason);
    }

    // ------------------------------------------------------------------
    // Views
    // ------------------------------------------------------------------

    function totalReserveUsd6() external view returns (uint256) {
        return reserves.totalActiveValueUsd6();
    }

    function freeReserveUsd6() external view returns (uint256) {
        uint256 required = _applyCollateralBps(
            outstandingM1Usd6 + outstandingM2Usd6
        );
        uint256 total = reserves.totalActiveValueUsd6();
        return total > required ? total - required : 0;
    }

    // ------------------------------------------------------------------
    // Internals
    // ------------------------------------------------------------------

    function _applyCollateralBps(uint256 base) internal view returns (uint256) {
        return (base * collateralizationBps) / 10000;
    }

    function _toTokenUnits(IControllableToken token, uint256 amountUsd6)
        internal
        view
        returns (uint256)
    {
        // Converts a USD6 (6-decimal fixed-point) amount into the token's
        // native unit. For tokens with decimals < 6 the integer division
        // truncates, which is a latent precision-loss concern if this
        // controller is ever pointed at a token finer than whole units
        // (e.g. decimals=0..5). The shipped M1/M2 both use decimals=6 so
        // the branch is unreachable today; it is kept for forward-compat
        // but should be audited before bonding any sub-6-decimal token.
        uint8 d = token.decimals();
        if (d == 6) {
            return amountUsd6;
        }
        if (d > 6) {
            return amountUsd6 * (10 ** (d - 6));
        }
        return amountUsd6 / (10 ** (6 - d));
    }
}
