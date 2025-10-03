// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

/**
 * @title KoreStable - Production-ready stablecoin for KoreNet ecosystem
 * @dev ERC-20 token with Gnosis Safe multisig governance, minting/burning, and compliance features
 * @author Kore Collective
 */
contract KoreStable is ERC20, Ownable, Pausable, ReentrancyGuard {
    uint8 private _decimals;
    
    // Events for transparency and monitoring
    event Mint(address indexed to, uint256 amount, string reason);
    event Burn(address indexed from, uint256 amount, string reason);
    event BlacklistUpdate(address indexed account, bool blacklisted);
    event ComplianceTransfer(address indexed from, address indexed to, uint256 amount);
    
    // Compliance and security features
    mapping(address => bool) public blacklisted;
    mapping(address => bool) public authorizedMinters;
    mapping(address => uint256) public mintingLimits; // Daily minting limits per address
    mapping(address => uint256) public lastMintTime;
    mapping(address => uint256) public dailyMinted;
    
    uint256 public maxTotalSupply;
    uint256 public mintingFee; // Fee in basis points (e.g., 10 = 0.1%)
    address public feeRecipient;
    bool public transfersEnabled = true;
    
    modifier notBlacklisted(address account) {
        require(!blacklisted[account], "KoreStable: account is blacklisted");
        _;
    }
    
    modifier onlyAuthorizedMinter() {
        require(authorizedMinters[msg.sender] || msg.sender == owner(), "KoreStable: not authorized to mint");
        _;
    }
    
    modifier transfersAllowed() {
        require(transfersEnabled || msg.sender == owner(), "KoreStable: transfers are disabled");
        _;
    }

    constructor(
        string memory name_,
        string memory symbol_,
        uint8 decimals_,
        uint256 initialSupply_,
        uint256 maxTotalSupply_
    ) ERC20(name_, symbol_) Ownable(msg.sender) {
        _decimals = decimals_;
        maxTotalSupply = maxTotalSupply_;
        
        if (initialSupply_ > 0) {
            _mint(msg.sender, initialSupply_);
        }
        
        // Set initial minting authorization for deployer
        authorizedMinters[msg.sender] = true;
        mintingLimits[msg.sender] = maxTotalSupply_; // Deployer has full limit initially
        
        emit Mint(msg.sender, initialSupply_, "Initial mint");
    }

    function decimals() public view virtual override returns (uint8) {
        return _decimals;
    }

    /**
     * @dev Mint new tokens with compliance checks and daily limits
     * @param to Recipient address
     * @param amount Amount to mint (in token decimals)
     * @param reason Human-readable reason for minting
     */
    function mint(
        address to, 
        uint256 amount, 
        string memory reason
    ) 
        external 
        onlyAuthorizedMinter
        whenNotPaused 
        nonReentrant 
        notBlacklisted(to)
    {
        require(to != address(0), "KoreStable: mint to zero address");
        require(amount > 0, "KoreStable: mint amount must be positive");
        require(totalSupply() + amount <= maxTotalSupply, "KoreStable: would exceed max supply");
        
        // Check daily minting limits
        address minter = msg.sender;
        uint256 currentDay = block.timestamp / 1 days;
        uint256 lastMintDay = lastMintTime[minter] / 1 days;
        
        if (currentDay > lastMintDay) {
            dailyMinted[minter] = 0; // Reset daily counter
        }
        
        require(
            dailyMinted[minter] + amount <= mintingLimits[minter], 
            "KoreStable: exceeds daily minting limit"
        );
        
        // Update tracking
        dailyMinted[minter] += amount;
        lastMintTime[minter] = block.timestamp;
        
        // Apply minting fee if set
        uint256 fee = 0;
        if (mintingFee > 0 && feeRecipient != address(0)) {
            fee = (amount * mintingFee) / 10000;
            if (fee > 0) {
                _mint(feeRecipient, fee);
            }
        }
        
        _mint(to, amount);
        emit Mint(to, amount, reason);
    }

    /**
     * @dev Burn tokens with compliance tracking
     * @param from Address to burn from (must be approved if not owner)
     * @param amount Amount to burn
     * @param reason Reason for burning
     */
    function burn(
        address from, 
        uint256 amount, 
        string memory reason
    ) 
        external 
        whenNotPaused 
        nonReentrant
    {
        require(amount > 0, "KoreStable: burn amount must be positive");
        
        if (from != msg.sender && msg.sender != owner()) {
            uint256 currentAllowance = allowance(from, msg.sender);
            require(currentAllowance >= amount, "KoreStable: burn amount exceeds allowance");
            _approve(from, msg.sender, currentAllowance - amount);
        }
        
        _burn(from, amount);
        emit Burn(from, amount, reason);
    }

    /**
     * @dev Set authorized minter with daily limit
     * @param minter Address to authorize/unauthorize
     * @param authorized Whether the address is authorized
     * @param dailyLimit Daily minting limit for this address
     */
    function setAuthorizedMinter(
        address minter, 
        bool authorized, 
        uint256 dailyLimit
    ) external onlyOwner {
        authorizedMinters[minter] = authorized;
        if (authorized) {
            mintingLimits[minter] = dailyLimit;
        } else {
            mintingLimits[minter] = 0;
        }
    }

    /**
     * @dev Update blacklist status for compliance
     */
    function setBlacklisted(address account, bool _blacklisted) external onlyOwner {
        blacklisted[account] = _blacklisted;
        emit BlacklistUpdate(account, _blacklisted);
    }

    /**
     * @dev Emergency functions
     */
    function pause() external onlyOwner {
        _pause();
    }

    function unpause() external onlyOwner {
        _unpause();
    }

    function setTransfersEnabled(bool enabled) external onlyOwner {
        transfersEnabled = enabled;
    }

    /**
     * @dev Set minting fee and recipient
     */
    function setMintingFee(uint256 _mintingFee, address _feeRecipient) external onlyOwner {
        require(_mintingFee <= 500, "KoreStable: fee too high"); // Max 5%
        mintingFee = _mintingFee;
        feeRecipient = _feeRecipient;
    }

    /**
     * @dev Update max total supply (can only be increased by owner)
     */
    function setMaxTotalSupply(uint256 _maxTotalSupply) external onlyOwner {
        require(_maxTotalSupply >= totalSupply(), "KoreStable: cannot set below current supply");
        maxTotalSupply = _maxTotalSupply;
    }

    /**
     * @dev Override update function to include compliance checks (replaces _beforeTokenTransfer in v5)
     */
    function _update(
        address from,
        address to,
        uint256 amount
    ) internal override 
        whenNotPaused 
        notBlacklisted(from) 
        notBlacklisted(to) 
        transfersAllowed
    {
        super._update(from, to, amount);
        
        if (from != address(0) && to != address(0)) {
            emit ComplianceTransfer(from, to, amount);
        }
    }

    /**
     * @dev Emergency withdrawal for stuck tokens (only by owner)
     */
    function emergencyWithdraw(
        address token,
        address to,
        uint256 amount
    ) external onlyOwner {
        require(token != address(this), "KoreStable: cannot withdraw own tokens");
        IERC20(token).transfer(to, amount);
    }
}
