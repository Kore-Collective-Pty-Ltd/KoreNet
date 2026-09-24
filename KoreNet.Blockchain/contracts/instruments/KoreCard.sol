// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title KoreCard — Card-linked token vault
 * @notice On-chain balance vault for KoreNet card programs. Cards are
 *         represented by a bytes32 `cardId` (keccak of PAN+mint, never the PAN
 *         itself). Card admins load and unload balances; a CARD_SETTLEMENT
 *         role executes settlements (debits) up to per-card daily limits.
 *         Card-holder address binding enables on-chain 1:1 pulls.
 */
contract KoreCard is Pausable, ReentrancyGuard, AccessControl {
    using SafeERC20 for IERC20;

    bytes32 public constant PAUSER_ROLE           = keccak256("PAUSER_ROLE");
    bytes32 public constant CARD_ADMIN            = keccak256("CARD_ADMIN");
    bytes32 public constant CARD_SETTLEMENT_ROLE  = keccak256("CARD_SETTLEMENT_ROLE");

    IERC20 public immutable currency;

    struct Card {
        address holder;
        uint256 balance;
        uint256 dailyLimit;
        uint256 dailySpent;
        uint64  dayBucket;
        bool    active;
        bool    exists;
    }

    mapping(bytes32 => Card) public cards;
    bytes32[] private _cardIds;

    event CardRegistered(bytes32 indexed cardId, address indexed holder, uint256 dailyLimit);
    event CardLoaded(bytes32 indexed cardId, uint256 amount, uint256 newBalance);
    event CardUnloaded(bytes32 indexed cardId, uint256 amount, uint256 newBalance);
    event CardSettled(bytes32 indexed cardId, address indexed to, uint256 amount, bytes32 settlementRef);
    event CardActivated(bytes32 indexed cardId, bool active);
    event DailyLimitUpdated(bytes32 indexed cardId, uint256 newLimit);

    error UnknownCard(bytes32 id);
    error CardInactive(bytes32 id);
    error DailyLimitExceeded(bytes32 id, uint256 requested, uint256 remaining);
    error InsufficientBalance(bytes32 id, uint256 requested, uint256 balance);

    constructor(address admin, address currency_) {
        require(admin != address(0) && currency_ != address(0), "KCARD: zero");
        currency = IERC20(currency_);
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,           admin);
        _grantRole(CARD_ADMIN,            admin);
        _grantRole(CARD_SETTLEMENT_ROLE,  admin);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function registerCard(bytes32 cardId, address holder, uint256 dailyLimit) external onlyRole(CARD_ADMIN) {
        require(holder != address(0), "KCARD: holder=0");
        Card storage c = cards[cardId];
        require(!c.exists, "KCARD: exists");
        c.exists    = true;
        c.active    = true;
        c.holder    = holder;
        c.dailyLimit = dailyLimit;
        c.dayBucket = _today();
        _cardIds.push(cardId);
        emit CardRegistered(cardId, holder, dailyLimit);
    }

    function setCardActive(bytes32 cardId, bool active) external onlyRole(CARD_ADMIN) {
        Card storage c = cards[cardId];
        if (!c.exists) revert UnknownCard(cardId);
        c.active = active;
        emit CardActivated(cardId, active);
    }

    function setDailyLimit(bytes32 cardId, uint256 newLimit) external onlyRole(CARD_ADMIN) {
        Card storage c = cards[cardId];
        if (!c.exists) revert UnknownCard(cardId);
        c.dailyLimit = newLimit;
        emit DailyLimitUpdated(cardId, newLimit);
    }

    function load(bytes32 cardId, uint256 amount) external nonReentrant whenNotPaused {
        Card storage c = cards[cardId];
        if (!c.exists) revert UnknownCard(cardId);
        require(amount > 0, "KCARD: amount=0");
        currency.safeTransferFrom(msg.sender, address(this), amount);
        c.balance += amount;
        emit CardLoaded(cardId, amount, c.balance);
    }

    function unload(bytes32 cardId, uint256 amount) external nonReentrant whenNotPaused {
        Card storage c = cards[cardId];
        if (!c.exists) revert UnknownCard(cardId);
        require(msg.sender == c.holder || hasRole(CARD_ADMIN, msg.sender), "KCARD: !auth");
        if (amount > c.balance) revert InsufficientBalance(cardId, amount, c.balance);
        c.balance -= amount;
        currency.safeTransfer(msg.sender == c.holder ? c.holder : msg.sender, amount);
        emit CardUnloaded(cardId, amount, c.balance);
    }

    function settle(bytes32 cardId, address to, uint256 amount, bytes32 settlementRef)
        external
        onlyRole(CARD_SETTLEMENT_ROLE)
        nonReentrant
        whenNotPaused
    {
        Card storage c = cards[cardId];
        if (!c.exists) revert UnknownCard(cardId);
        if (!c.active) revert CardInactive(cardId);
        require(to != address(0) && amount > 0, "KCARD: bad");
        if (amount > c.balance) revert InsufficientBalance(cardId, amount, c.balance);

        uint64 today = _today();
        if (c.dayBucket != today) { c.dayBucket = today; c.dailySpent = 0; }
        uint256 remaining = c.dailyLimit > c.dailySpent ? c.dailyLimit - c.dailySpent : 0;
        if (c.dailyLimit != 0 && amount > remaining) revert DailyLimitExceeded(cardId, amount, remaining);

        c.dailySpent += amount;
        c.balance    -= amount;
        currency.safeTransfer(to, amount);
        emit CardSettled(cardId, to, amount, settlementRef);
    }

    function cardCount() external view returns (uint256) { return _cardIds.length; }
    function cardIdAt(uint256 i) external view returns (bytes32) { return _cardIds[i]; }

    function _today() private view returns (uint64) { return uint64(block.timestamp / 1 days); }
}
