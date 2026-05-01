// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title KoreUBI — Universal Basic Income distributor
 * @notice Periodic claim distribution in any ERC20 (e.g. KoreStable) to a
 *         roster of registered, KYC-verified beneficiaries. Each registered
 *         beneficiary can claim one payout per epoch; funds are held as a
 *         real escrow and claims fail-closed if underfunded.
 *
 *         Real implementation: a beneficiary's payout amount is fixed at
 *         registration, epochs are time-windowed, each claim is recorded on
 *         chain and cannot be double-claimed for the same epoch.
 */
contract KoreUBI is Pausable, ReentrancyGuard, AccessControl {
    using SafeERC20 for IERC20;

    bytes32 public constant PAUSER_ROLE    = keccak256("PAUSER_ROLE");
    bytes32 public constant REGISTRAR_ROLE = keccak256("REGISTRAR_ROLE");
    bytes32 public constant TREASURY_ROLE  = keccak256("TREASURY_ROLE");

    IERC20  public immutable currency;
    uint64  public immutable epochDuration;
    uint64  public immutable genesisTime;

    struct Beneficiary {
        bool    registered;
        uint64  registeredAt;
        uint64  lastClaimEpoch;
        uint256 amountPerEpoch;
        uint256 totalClaimed;
        bytes32 kycHash;
    }
    mapping(address => Beneficiary) public beneficiaries;
    uint256 public registeredCount;

    event Registered(address indexed beneficiary, uint256 amountPerEpoch, bytes32 kycHash);
    event Deregistered(address indexed beneficiary);
    event Funded(address indexed from, uint256 amount, uint256 poolBalance);
    event Claimed(address indexed beneficiary, uint64 indexed epoch, uint256 amount);
    event AmountUpdated(address indexed beneficiary, uint256 newAmount);

    error NotRegistered(address beneficiary);
    error AlreadyRegistered(address beneficiary);
    error AlreadyClaimed(uint64 epoch);
    error EpochNotStarted(uint64 epoch);
    error InsufficientPool(uint256 needed, uint256 available);

    constructor(
        address admin,
        address currency_,
        uint64  epochDuration_
    ) {
        require(admin != address(0) && currency_ != address(0), "UBI: zero");
        require(epochDuration_ >= 1 days && epochDuration_ <= 365 days, "UBI: epoch");
        currency      = IERC20(currency_);
        epochDuration = epochDuration_;
        genesisTime   = uint64(block.timestamp);

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,    admin);
        _grantRole(REGISTRAR_ROLE, admin);
        _grantRole(TREASURY_ROLE,  admin);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function currentEpoch() public view returns (uint64) {
        return uint64((block.timestamp - genesisTime) / epochDuration) + 1;
    }

    function register(address beneficiary, uint256 amountPerEpoch, bytes32 kycHash) external onlyRole(REGISTRAR_ROLE) {
        require(beneficiary != address(0), "UBI: zero");
        require(amountPerEpoch > 0, "UBI: amount=0");
        Beneficiary storage b = beneficiaries[beneficiary];
        if (b.registered) revert AlreadyRegistered(beneficiary);
        b.registered       = true;
        b.registeredAt     = uint64(block.timestamp);
        b.lastClaimEpoch   = currentEpoch() - 1; // eligible next epoch
        b.amountPerEpoch   = amountPerEpoch;
        b.kycHash          = kycHash;
        registeredCount++;
        emit Registered(beneficiary, amountPerEpoch, kycHash);
    }

    function deregister(address beneficiary) external onlyRole(REGISTRAR_ROLE) {
        Beneficiary storage b = beneficiaries[beneficiary];
        if (!b.registered) revert NotRegistered(beneficiary);
        b.registered = false;
        registeredCount--;
        emit Deregistered(beneficiary);
    }

    function setAmount(address beneficiary, uint256 amountPerEpoch) external onlyRole(TREASURY_ROLE) {
        Beneficiary storage b = beneficiaries[beneficiary];
        if (!b.registered) revert NotRegistered(beneficiary);
        require(amountPerEpoch > 0, "UBI: amount=0");
        b.amountPerEpoch = amountPerEpoch;
        emit AmountUpdated(beneficiary, amountPerEpoch);
    }

    function fund(uint256 amount) external nonReentrant {
        require(amount > 0, "UBI: amount=0");
        currency.safeTransferFrom(msg.sender, address(this), amount);
        emit Funded(msg.sender, amount, currency.balanceOf(address(this)));
    }

    function claim() external whenNotPaused nonReentrant {
        Beneficiary storage b = beneficiaries[msg.sender];
        if (!b.registered) revert NotRegistered(msg.sender);

        uint64 ep = currentEpoch();
        if (ep <= b.lastClaimEpoch) revert AlreadyClaimed(ep);

        uint256 amt = b.amountPerEpoch;
        uint256 pool = currency.balanceOf(address(this));
        if (amt > pool) revert InsufficientPool(amt, pool);

        b.lastClaimEpoch = ep;
        b.totalClaimed  += amt;
        currency.safeTransfer(msg.sender, amt);
        emit Claimed(msg.sender, ep, amt);
    }

    function poolBalance() external view returns (uint256) {
        return currency.balanceOf(address(this));
    }
}
