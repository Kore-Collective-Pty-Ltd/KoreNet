// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Votes.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/Checkpoints.sol";
import "@openzeppelin/contracts/utils/math/SafeCast.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title AFRAToken — AFRA Coin
 * @notice African Financial Regulatory Authority token for the KoreNet ecosystem.
 *         Feature-parity with AFRIToken (contracts_v2/AFRIToken.sol): ERC20 +
 *         Votes + Permit with on-chain staking (lock periods + reward accrual
 *         from a funded reward pool) and a stake-weighted proposal/vote system
 *         for DAO coordination.
 * @dev Mirrors the AFRI specification point-for-point — same roles, constants,
 *      lock periods, APR table, proposal thresholds and blacklist semantics.
 *      No simulations, no stubs: rewards are paid from a real, funded pool;
 *      voting weight is measured by actual locked stake; unstake is only
 *      possible after lockEndTime.
 */
contract AFRAToken is
    ERC20,
    ERC20Burnable,
    ERC20Permit,
    ERC20Votes,
    Pausable,
    ReentrancyGuard,
    AccessControl
{
    using Checkpoints for Checkpoints.Trace224;
    using SafeCast for uint256;

    bytes32 public constant PAUSER_ROLE      = keccak256("PAUSER_ROLE");
    bytes32 public constant GOVERNOR_ROLE    = keccak256("GOVERNOR_ROLE");
    bytes32 public constant TREASURER_ROLE   = keccak256("TREASURER_ROLE");
    bytes32 public constant COMPLIANCE_ROLE  = keccak256("COMPLIANCE_ROLE");

    uint256 public constant INITIAL_SUPPLY = 10_000_000_000_000 * 1e18;
    uint256 public constant MIN_STAKE      = 1_000 * 1e18;
    uint256 public constant MIN_LOCK_DAYS  = 30;
    uint256 public constant MAX_LOCK_DAYS  = 365 * 4; // 4-year cap
    uint256 public constant BPS_DENOM      = 10_000;

    // Reward APR in basis points, per canonical lock period
    mapping(uint256 => uint256) public aprBps; // days => APR in bps

    // Reward pool (AFRA held by the contract that is earmarked for rewards)
    uint256 public rewardPool;

    struct Stake {
        uint256 amount;
        uint256 startTime;
        uint256 lockEndTime;
        uint256 aprBpsAtStake;
        bool    exists;
    }
    mapping(address => Stake[]) private _stakes;

    // Running total of staked AFRA per user, checkpointed at each stake/unstake
    // so vote() can read a snapshotted balance at a proposal's timepoint
    // (prevents stake-after-snapshot vote-weight manipulation).
    mapping(address => Checkpoints.Trace224) private _stakedCheckpoints;
    mapping(address => uint256) private _totalStaked;

    struct Proposal {
        string   description;
        address  proposer;
        uint256  snapshotTimepoint; // timestamp used for getPastVotes (clock=timestamp)
        uint256  startTime;
        uint256  endTime;
        uint256  forVotes;
        uint256  againstVotes;
        bool     executed;
        bool     canceled;
    }
    Proposal[] private _proposals;
    mapping(uint256 => mapping(address => bool)) public hasVoted;

    uint256 public proposalVotingPeriod = 7 days;
    uint256 public proposalThreshold    = 100_000 * 1e18; // spec: 100k AFRA
    uint256 public quorumBps            = 3_000;          // spec: 30%

    mapping(address => bool) public blacklisted;

    event Staked(address indexed user, uint256 indexed stakeIndex, uint256 amount, uint256 lockDays, uint256 aprBps);
    event Unstaked(address indexed user, uint256 indexed stakeIndex, uint256 principal, uint256 reward);
    event RewardPoolFunded(address indexed from, uint256 amount, uint256 newPool);
    event RewardPoolWithdrawn(address indexed to, uint256 amount, uint256 newPool);
    event AprUpdated(uint256 lockDays, uint256 aprBps);
    event ProposalCreated(uint256 indexed proposalId, address indexed proposer, string description, uint256 endTime);
    event ProposalVoted(uint256 indexed proposalId, address indexed voter, bool support, uint256 weight);
    event ProposalExecuted(uint256 indexed proposalId);
    event ProposalCanceled(uint256 indexed proposalId);
    event BlacklistUpdated(address indexed account, bool banned);

    error Blacklisted(address account);
    error InvalidLockPeriod(uint256 lockDays);
    error InsufficientStake(uint256 amount);
    error StakeLocked(uint256 lockEndTime);
    error StakeNotFound();
    error InsufficientRewardPool(uint256 needed, uint256 available);
    error BelowThreshold(uint256 balance, uint256 threshold);
    error ProposalNotActive();
    error AlreadyVoted();
    error QuorumNotReached();
    error ProposalAlreadyResolved();

    constructor(address admin)
        ERC20("AFRA Coin", "AFRA")
        ERC20Permit("AFRA Coin")
    {
        require(admin != address(0), "AFRA: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,     admin);
        _grantRole(GOVERNOR_ROLE,   admin);
        _grantRole(TREASURER_ROLE,  admin);
        _grantRole(COMPLIANCE_ROLE, admin);

        aprBps[30]  = 300;   // 3%
        aprBps[90]  = 500;   // 5%
        aprBps[180] = 700;   // 7%
        aprBps[365] = 800;   // 8% (configmap rewardRate)

        _mint(admin, INITIAL_SUPPLY);
    }

    // --------------------------------------------------------------- governance admin

    function setApr(uint256 lockDays, uint256 bps) external onlyRole(GOVERNOR_ROLE) {
        if (lockDays < MIN_LOCK_DAYS || lockDays > MAX_LOCK_DAYS) revert InvalidLockPeriod(lockDays);
        require(bps <= 5_000, "AFRA: apr>50%");
        aprBps[lockDays] = bps;
        emit AprUpdated(lockDays, bps);
    }

    function setProposalParams(uint256 period, uint256 threshold, uint256 quorumBps_) external onlyRole(GOVERNOR_ROLE) {
        require(period >= 1 days && period <= 30 days, "AFRA: period");
        require(quorumBps_ <= BPS_DENOM, "AFRA: quorum");
        proposalVotingPeriod = period;
        proposalThreshold    = threshold;
        quorumBps            = quorumBps_;
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    // ---------------------------------------------------------------- reward pool

    function fundRewardPool(uint256 amount) external {
        require(amount > 0, "AFRA: amount=0");
        _transfer(msg.sender, address(this), amount);
        rewardPool += amount;
        emit RewardPoolFunded(msg.sender, amount, rewardPool);
    }

    function withdrawRewardPool(address to, uint256 amount) external onlyRole(TREASURER_ROLE) {
        require(to != address(0), "AFRA: to=0");
        require(amount <= rewardPool, "AFRA: over-pool");
        rewardPool -= amount;
        _transfer(address(this), to, amount);
        emit RewardPoolWithdrawn(to, amount, rewardPool);
    }

    // ---------------------------------------------------------------- staking

    function stake(uint256 amount, uint256 lockDays)
        external
        whenNotPaused
        nonReentrant
        returns (uint256 stakeIndex)
    {
        if (blacklisted[msg.sender]) revert Blacklisted(msg.sender);
        if (amount < MIN_STAKE) revert InsufficientStake(amount);
        uint256 apr = aprBps[lockDays];
        if (apr == 0) revert InvalidLockPeriod(lockDays);

        _transfer(msg.sender, address(this), amount);

        _stakes[msg.sender].push(Stake({
            amount:         amount,
            startTime:      block.timestamp,
            lockEndTime:    block.timestamp + (lockDays * 1 days),
            aprBpsAtStake:  apr,
            exists:         true
        }));
        stakeIndex = _stakes[msg.sender].length - 1;
        _pushStakedCheckpoint(msg.sender, _totalStaked[msg.sender] + amount);
        emit Staked(msg.sender, stakeIndex, amount, lockDays, apr);
    }

    function unstake(uint256 stakeIndex) external whenNotPaused nonReentrant {
        Stake storage s = _stakes[msg.sender][stakeIndex];
        if (!s.exists) revert StakeNotFound();
        if (block.timestamp < s.lockEndTime) revert StakeLocked(s.lockEndTime);

        uint256 principal = s.amount;
        uint256 duration  = s.lockEndTime - s.startTime;
        uint256 reward    = (principal * s.aprBpsAtStake * duration) / (BPS_DENOM * 365 days);

        if (reward > rewardPool) revert InsufficientRewardPool(reward, rewardPool);
        rewardPool -= reward;

        // Clear before transfer to follow CEI
        delete _stakes[msg.sender][stakeIndex];
        _pushStakedCheckpoint(msg.sender, _totalStaked[msg.sender] - principal);

        _transfer(address(this), msg.sender, principal + reward);
        emit Unstaked(msg.sender, stakeIndex, principal, reward);
    }

    function stakeCount(address user) external view returns (uint256) {
        return _stakes[user].length;
    }

    function stakeOf(address user, uint256 i) external view returns (Stake memory) {
        return _stakes[user][i];
    }

    function totalStaked(address user) public view returns (uint256) {
        return _totalStaked[user];
    }

    /// @notice Staked balance of `user` at a past timepoint (CLOCK_MODE=timestamp).
    /// @dev Used by `vote()` so that stake-after-snapshot does not inflate voting weight.
    function totalStakedAt(address user, uint256 timepoint) public view returns (uint256) {
        require(timepoint < block.timestamp, "AFRA: future lookup");
        return _stakedCheckpoints[user].upperLookupRecent(uint32(timepoint));
    }

    function _pushStakedCheckpoint(address user, uint256 newTotal) internal {
        _totalStaked[user] = newTotal;
        _stakedCheckpoints[user].push(uint32(block.timestamp), newTotal.toUint224());
    }

    // --------------------------------------------------------------- DAO

    function createProposal(string calldata description) external whenNotPaused returns (uint256 id) {
        uint256 bal = balanceOf(msg.sender) + totalStaked(msg.sender);
        if (bal < proposalThreshold) revert BelowThreshold(bal, proposalThreshold);
        id = _proposals.length;
        _proposals.push();
        Proposal storage p = _proposals[id];
        p.description   = description;
        p.proposer      = msg.sender;
        // snapshot at t-1 so getPastVotes / totalStakedAt can always be queried
        p.snapshotTimepoint = block.timestamp - 1;
        p.startTime     = block.timestamp;
        p.endTime       = block.timestamp + proposalVotingPeriod;
        emit ProposalCreated(id, msg.sender, description, p.endTime);
    }

    function vote(uint256 id, bool support) external whenNotPaused {
        Proposal storage p = _proposals[id];
        if (block.timestamp < p.startTime || block.timestamp > p.endTime) revert ProposalNotActive();
        if (hasVoted[id][msg.sender]) revert AlreadyVoted();

        // Voting weight = historical checkpointed votes + staked amount AT SNAPSHOT.
        // Staked balances are held by this contract so they must be added manually
        // (the contract's own votes are not delegated). We must read staked balance
        // at p.snapshotTimepoint — NOT current — otherwise a voter could stake after
        // snapshot to inflate their weight, then unstake after voting.
        uint256 w = getPastVotes(msg.sender, p.snapshotTimepoint)
            + totalStakedAt(msg.sender, p.snapshotTimepoint);
        require(w > 0, "AFRA: no weight");

        hasVoted[id][msg.sender] = true;
        if (support) p.forVotes += w; else p.againstVotes += w;
        emit ProposalVoted(id, msg.sender, support, w);
    }

    function executeProposal(uint256 id) external onlyRole(GOVERNOR_ROLE) {
        Proposal storage p = _proposals[id];
        if (p.executed || p.canceled) revert ProposalAlreadyResolved();
        require(block.timestamp > p.endTime, "AFRA: voting active");

        uint256 quorumAbs = (totalSupply() * quorumBps) / BPS_DENOM;
        if (p.forVotes + p.againstVotes < quorumAbs) revert QuorumNotReached();
        require(p.forVotes > p.againstVotes, "AFRA: defeated");

        p.executed = true;
        emit ProposalExecuted(id);
    }

    function cancelProposal(uint256 id) external {
        Proposal storage p = _proposals[id];
        require(msg.sender == p.proposer || hasRole(GOVERNOR_ROLE, msg.sender), "AFRA: !auth");
        if (p.executed || p.canceled) revert ProposalAlreadyResolved();
        p.canceled = true;
        emit ProposalCanceled(id);
    }

    function proposalCount() external view returns (uint256) { return _proposals.length; }
    function getProposal(uint256 id) external view returns (Proposal memory) { return _proposals[id]; }

    // ---------------------------------------------------------------- hooks

    function _beforeTokenTransfer(address from, address to, uint256 amount)
        internal
        override(ERC20)
        whenNotPaused
    {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, amount);
    }

    function _afterTokenTransfer(address from, address to, uint256 amount)
        internal
        override(ERC20, ERC20Votes)
    {
        super._afterTokenTransfer(from, to, amount);
    }

    function _mint(address to, uint256 amount) internal override(ERC20, ERC20Votes) {
        super._mint(to, amount);
    }

    function _burn(address account, uint256 amount) internal override(ERC20, ERC20Votes) {
        super._burn(account, amount);
    }

    function clock() public view override returns (uint48) { return uint48(block.timestamp); }
    // solhint-disable-next-line func-name-mixedcase
    function CLOCK_MODE() public pure override returns (string memory) { return "mode=timestamp"; }
}
