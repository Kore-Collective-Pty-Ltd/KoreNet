// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import "@openzeppelin/contracts/token/ERC1155/extensions/ERC1155Supply.sol";
import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title KoreBond — NCD / Sovereign Bond tokenization (ERC-1155)
 * @notice Tokenizes Negotiable Certificates of Deposit (NCDs) and similar
 *         fixed-income instruments issued by KoreNet counterparties. Each
 *         series has: principal per note, coupon (bps, annual), tenor, ISIN,
 *         and a settlement currency (an IERC20 — e.g. KoreStable USD).
 *         Holders can claim accrued coupons periodically and redeem principal
 *         at maturity. All cashflows are funded up-front by the issuer into
 *         a per-series escrow so payouts are deterministic (no simulation).
 */
contract KoreBond is ERC1155, ERC1155Supply, Pausable, ReentrancyGuard, AccessControl {
    using SafeERC20 for IERC20;

    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");
    bytes32 public constant ISSUER_ROLE = keccak256("ISSUER_ROLE");
    bytes32 public constant REGISTRAR_ROLE = keccak256("REGISTRAR_ROLE");

    struct Series {
        string   isin;            // e.g. "XS1234567890"
        string   issuer;          // e.g. "Investec Bank Ltd"
        address  currency;        // settlement ERC20
        uint256  principal;       // principal per bond unit (in currency decimals)
        uint256  couponBps;       // annual coupon, basis points
        uint32   couponIntervals; // number of coupon payments (e.g. 4 for quarterly 1y)
        uint64   issueTime;
        uint64   maturityTime;
        uint256  unitsIssued;
        uint256  principalEscrow; // currency locked for principal redemption
        uint256  couponEscrow;    // currency locked for all coupon payments
        bool     matured;
        bool     defaulted;
    }

    mapping(uint256 => Series) public series;
    // Number of units that a holder has already been paid coupon for, per series / period.
    // Claims pay only for (balance - claimedUnits); on transfer, excess claimed units are
    // carried to the recipient so the same units never pay a coupon twice.
    mapping(uint256 => mapping(uint32 => mapping(address => uint256))) public couponClaimedUnits;
    // NOTE: there is no principalClaimed flag. Principal redemption burns the
    // units it pays for (see redeemPrincipal), so "each unit is redeemed at
    // most once" is enforced by supply rather than a per-address boolean.
    // The prior boolean caused a permanent lockout: an address that fully
    // redeemed and later received new units of the same series could never
    // redeem those new units.
    uint256 public nextSeriesId = 1;

    event SeriesIssued(
        uint256 indexed id,
        string isin,
        string issuer,
        address currency,
        uint256 unitsIssued,
        uint256 principal,
        uint256 couponBps,
        uint32  couponIntervals,
        uint64  maturityTime
    );
    event CouponFunded(uint256 indexed id, uint256 amount);
    event PrincipalFunded(uint256 indexed id, uint256 amount);
    event CouponClaimed(uint256 indexed id, uint32 indexed period, address indexed holder, uint256 amount);
    event PrincipalRedeemed(uint256 indexed id, address indexed holder, uint256 amount);
    event SeriesMatured(uint256 indexed id);
    event SeriesDefaulted(uint256 indexed id, string reason);

    error SeriesNotFound(uint256 id);
    error NotMatured(uint256 id, uint64 maturityTime);
    error AlreadyMatured(uint256 id);
    error CouponPeriodInvalid(uint256 id, uint32 period);
    error AlreadyClaimed();
    error InsufficientEscrow(uint256 needed, uint256 available);
    error InvalidParams();

    constructor(address admin, string memory uri_) ERC1155(uri_) {
        require(admin != address(0), "KBOND: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,    admin);
        _grantRole(ISSUER_ROLE,    admin);
        _grantRole(REGISTRAR_ROLE, admin);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function issueSeries(
        string calldata isin,
        string calldata issuer,
        address currency,
        address receiver,
        uint256 unitsToIssue,
        uint256 principal,
        uint256 couponBps,
        uint32  couponIntervals,
        uint64  tenorSeconds
    ) external onlyRole(ISSUER_ROLE) whenNotPaused returns (uint256 id) {
        if (currency == address(0) || receiver == address(0)) revert InvalidParams();
        if (principal == 0 || unitsToIssue == 0 || tenorSeconds == 0) revert InvalidParams();
        if (couponIntervals == 0 || couponBps > 10_000) revert InvalidParams();

        id = nextSeriesId++;
        series[id] = Series({
            isin:            isin,
            issuer:          issuer,
            currency:        currency,
            principal:       principal,
            couponBps:       couponBps,
            couponIntervals: couponIntervals,
            issueTime:       uint64(block.timestamp),
            maturityTime:    uint64(block.timestamp + tenorSeconds),
            unitsIssued:     unitsToIssue,
            principalEscrow: 0,
            couponEscrow:    0,
            matured:         false,
            defaulted:       false
        });

        _mint(receiver, id, unitsToIssue, "");
        emit SeriesIssued(id, isin, issuer, currency, unitsToIssue, principal, couponBps, couponIntervals, series[id].maturityTime);
    }

    function fundPrincipal(uint256 id, uint256 amount) external nonReentrant {
        Series storage s = series[id];
        if (s.issueTime == 0) revert SeriesNotFound(id);
        IERC20(s.currency).safeTransferFrom(msg.sender, address(this), amount);
        s.principalEscrow += amount;
        emit PrincipalFunded(id, amount);
    }

    function fundCoupon(uint256 id, uint256 amount) external nonReentrant {
        Series storage s = series[id];
        if (s.issueTime == 0) revert SeriesNotFound(id);
        IERC20(s.currency).safeTransferFrom(msg.sender, address(this), amount);
        s.couponEscrow += amount;
        emit CouponFunded(id, amount);
    }

    function couponAmountPerUnit(uint256 id) public view returns (uint256) {
        Series storage s = series[id];
        if (s.issueTime == 0) return 0;
        // (principal * couponBps / 10000) / couponIntervals
        return (s.principal * s.couponBps) / (10_000 * uint256(s.couponIntervals));
    }

    function couponPeriodEndTime(uint256 id, uint32 period) public view returns (uint64) {
        Series storage s = series[id];
        require(period >= 1 && period <= s.couponIntervals, "KBOND: period");
        uint256 step = (uint256(s.maturityTime) - uint256(s.issueTime)) / uint256(s.couponIntervals);
        return uint64(uint256(s.issueTime) + step * uint256(period));
    }

    function claimCoupon(uint256 id, uint32 period) external nonReentrant whenNotPaused {
        Series storage s = series[id];
        if (s.issueTime == 0) revert SeriesNotFound(id);
        if (period < 1 || period > s.couponIntervals) revert CouponPeriodInvalid(id, period);
        if (block.timestamp < couponPeriodEndTime(id, period)) revert CouponPeriodInvalid(id, period);

        uint256 bal     = balanceOf(msg.sender, id);
        uint256 claimed = couponClaimedUnits[id][period][msg.sender];
        if (claimed >= bal) revert AlreadyClaimed();
        uint256 unitsToPay = bal - claimed;

        uint256 perUnit = couponAmountPerUnit(id);
        uint256 owed = perUnit * unitsToPay;
        if (owed > s.couponEscrow) revert InsufficientEscrow(owed, s.couponEscrow);

        couponClaimedUnits[id][period][msg.sender] = bal;
        s.couponEscrow -= owed;
        IERC20(s.currency).safeTransfer(msg.sender, owed);
        emit CouponClaimed(id, period, msg.sender, owed);
    }

    function redeemPrincipal(uint256 id) external nonReentrant whenNotPaused {
        Series storage s = series[id];
        if (s.issueTime == 0) revert SeriesNotFound(id);
        if (block.timestamp < s.maturityTime) revert NotMatured(id, s.maturityTime);

        uint256 units = balanceOf(msg.sender, id);
        if (units == 0) revert AlreadyClaimed();

        uint256 owed = units * s.principal;
        if (owed > s.principalEscrow) revert InsufficientEscrow(owed, s.principalEscrow);

        s.principalEscrow -= owed;

        // Burn bondholder units as they are redeemed. Burning is the
        // single source of truth for "already redeemed" — a holder cannot
        // double-redeem because there are no units left to count, and an
        // address that previously redeemed can still redeem future units
        // they legitimately acquire.
        _burn(msg.sender, id, units);
        IERC20(s.currency).safeTransfer(msg.sender, owed);
        emit PrincipalRedeemed(id, msg.sender, owed);

        // Mark matured only once, when all units have been redeemed.
        if (!s.matured && totalSupply(id) == 0) {
            s.matured = true;
            emit SeriesMatured(id);
        }
    }

    function markDefault(uint256 id, string calldata reason) external onlyRole(REGISTRAR_ROLE) {
        Series storage s = series[id];
        if (s.issueTime == 0) revert SeriesNotFound(id);
        s.defaulted = true;
        emit SeriesDefaulted(id, reason);
    }

    // Required overrides
    //
    // Maintain the `couponClaimedUnits` counter on any movement that reduces
    // `from`'s balance (both transfers and burns):
    //
    //   * Transfers (`from != 0 && to != 0`): carry already-claimed units
    //     from `from` to `to`, so the same units cannot be transferred and
    //     claimed again for the same period. Fixes the double-claim attack
    //     where a user claims a coupon, transfers units to another address,
    //     and that address claims the coupon for the same units/period.
    //
    //   * Burns (`from != 0 && to == 0`, e.g. `redeemPrincipal`): cap
    //     `couponClaimedUnits[id][p][from]` at the post-burn balance without
    //     carrying the excess anywhere. If we did not do this, a holder who
    //     had claimed a coupon period on 10 units and then burned them to
    //     redeem principal would retain a stale `claimed = 10` counter; if
    //     they later received new un-claimed units of the same series from
    //     another holder, `claimCoupon` would see `claimed >= balance` and
    //     revert `AlreadyClaimed`, trapping the corresponding coupon escrow.
    //
    //   * Mints (`from == 0`): nothing to carry; `to`'s counter remains
    //     bounded by its balance and will be reconciled on the next transfer.
    function _beforeTokenTransfer(
        address operator,
        address from,
        address to,
        uint256[] memory ids,
        uint256[] memory values,
        bytes memory data
    ) internal override(ERC1155, ERC1155Supply) whenNotPaused {
        if (from != address(0)) {
            // First pass: accumulate total value moved off `from` per id so
            // the claimed-unit adjustment is correct even for safeBatchTransferFrom
            // or burnBatch with duplicate ids. Simple O(n²) dedup — batch sizes
            // are small and bounded by the ERC-1155 gas model.
            uint256[] memory uniqueIds = new uint256[](ids.length);
            uint256[] memory totalValues = new uint256[](ids.length);
            uint256 uniqueCount = 0;

            for (uint256 i = 0; i < ids.length; i++) {
                if (values[i] == 0) continue;
                bool found = false;
                for (uint256 j = 0; j < uniqueCount; j++) {
                    if (uniqueIds[j] == ids[i]) {
                        totalValues[j] += values[i];
                        found = true;
                        break;
                    }
                }
                if (!found) {
                    uniqueIds[uniqueCount] = ids[i];
                    totalValues[uniqueCount] = values[i];
                    uniqueCount++;
                }
            }

            // Second pass: reconcile `couponClaimedUnits` using the aggregated values.
            for (uint256 k = 0; k < uniqueCount; k++) {
                uint256 id = uniqueIds[k];
                uint256 value = totalValues[k];
                Series storage s = series[id];
                if (s.issueTime == 0) continue;
                uint256 balFromBefore = balanceOf(from, id);
                uint256 balFromAfter  = balFromBefore - value;
                uint32 intervals = s.couponIntervals;
                for (uint32 p = 1; p <= intervals; p++) {
                    uint256 claimedFrom = couponClaimedUnits[id][p][from];
                    if (claimedFrom == 0) continue;
                    if (claimedFrom > balFromAfter) {
                        uint256 excess = claimedFrom - balFromAfter;
                        couponClaimedUnits[id][p][from] = balFromAfter;
                        if (to != address(0)) {
                            // Transfer: the receiving address now owns units
                            // that have already been paid for this period.
                            couponClaimedUnits[id][p][to] += excess;
                        }
                        // Burn: excess is forfeited — the units no longer
                        // exist, so retaining the counter on `from` would
                        // only block legitimate future claims.
                    }
                }
            }
        }
        super._beforeTokenTransfer(operator, from, to, ids, values, data);
    }

    function supportsInterface(bytes4 interfaceId)
        public
        view
        override(ERC1155, AccessControl)
        returns (bool)
    {
        return super.supportsInterface(interfaceId);
    }
}
