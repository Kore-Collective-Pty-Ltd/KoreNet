// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";

/**
 * @title SplitForwarder - Advanced payment splitting contract for KoreNet
 * @dev Splits incoming payments (ERC20 or ETH) to multiple recipients with configurable percentages
 * @author Kore Collective
 */
contract SplitForwarder is Ownable, ReentrancyGuard, Pausable {
    // Constants
    uint16 public constant MAX_BPS = 10000; // 100% in basis points
    uint16 public constant MAX_RECIPIENTS = 10; // Maximum number of recipients
    
    struct Recipient {
        address addr;
        uint16 bps; // Basis points (10000 = 100%)
        string name; // Human-readable name
        bool active; // Whether this recipient is active
    }
    
    struct PaymentSplit {
        address token; // address(0) for ETH
        uint256 totalAmount;
        uint256 timestamp;
        address sender;
        uint256 recipientCount;
    }
    
    // State variables
    Recipient[] public recipients;
    mapping(address => bool) public authorizedForwarders;
    mapping(address => uint256) public totalForwarded; // Total forwarded per token
    mapping(address => mapping(address => uint256)) public recipientReceived; // recipient => token => amount
    
    uint256 public minForwardAmount = 1000; // Minimum amount to forward (to avoid dust)
    uint256 public forwardingFee = 0; // Fee in basis points
    address public feeRecipient;
    
    // Events
    event PaymentForwarded(
        address indexed token,
        address indexed sender,
        uint256 totalAmount,
        uint256 recipientCount,
        uint256 fee
    );
    
    event RecipientPaid(
        address indexed recipient,
        address indexed token,
        uint256 amount,
        string recipientName
    );
    
    event RecipientsUpdated(uint256 recipientCount, uint256 totalBPS);
    event AuthorizedForwarderUpdate(address indexed forwarder, bool authorized);
    event ForwardingFeeUpdate(uint256 newFee, address newFeeRecipient);
    
    modifier onlyAuthorizedForwarder() {
        require(
            authorizedForwarders[msg.sender] || msg.sender == owner(),
            "SplitForwarder: not authorized"
        );
        _;
    }
    
    modifier validRecipients() {
        require(recipients.length > 0, "SplitForwarder: no recipients configured");
        _;
    }

    constructor(
        address[] memory _addresses,
        uint16[] memory _bps,
        string[] memory _names
    ) Ownable(msg.sender) {
        require(_addresses.length == _bps.length, "SplitForwarder: length mismatch");
        require(_addresses.length == _names.length, "SplitForwarder: length mismatch");
        require(_addresses.length <= MAX_RECIPIENTS, "SplitForwarder: too many recipients");
        
        _setRecipients(_addresses, _bps, _names);
    }

    /**
     * @dev Forward ERC20 tokens to recipients
     * @param token Token contract address
     * @param amount Total amount to forward
     */
    function forwardERC20(
        address token, 
        uint256 amount
    ) 
        external 
        whenNotPaused 
        nonReentrant 
        validRecipients
        onlyAuthorizedForwarder
    {
        require(amount >= minForwardAmount, "SplitForwarder: amount below minimum");
        
        IERC20 tokenContract = IERC20(token);
        
        // Pull tokens from sender
        require(
            tokenContract.transferFrom(msg.sender, address(this), amount),
            "SplitForwarder: transfer failed"
        );
        
        _distributeTokens(token, amount, msg.sender);
    }

    /**
     * @dev Forward ERC20 tokens from contract balance (for received tokens)
     * @param token Token contract address
     */
    function forwardStoredERC20(address token) 
        external 
        whenNotPaused 
        nonReentrant 
        validRecipients
        onlyAuthorizedForwarder
    {
        IERC20 tokenContract = IERC20(token);
        uint256 balance = tokenContract.balanceOf(address(this));
        require(balance >= minForwardAmount, "SplitForwarder: insufficient balance");
        
        _distributeTokens(token, balance, address(this));
    }

    /**
     * @dev Forward native ETH to recipients
     */
    function forwardETH() 
        external 
        payable 
        whenNotPaused 
        nonReentrant 
        validRecipients
        onlyAuthorizedForwarder
    {
        require(msg.value >= minForwardAmount, "SplitForwarder: amount below minimum");
        _distributeETH(msg.value, msg.sender);
    }

    /**
     * @dev Internal function to distribute ERC20 tokens
     */
    function _distributeTokens(address token, uint256 amount, address sender) internal {
        uint256 totalBPS = _getTotalActiveBPS();
        require(totalBPS > 0, "SplitForwarder: no active recipients");
        
        IERC20 tokenContract = IERC20(token);
        uint256 distributed = 0;
        uint256 fee = 0;
        
        // Calculate and transfer fee if applicable
        if (forwardingFee > 0 && feeRecipient != address(0)) {
            fee = (amount * forwardingFee) / MAX_BPS;
            if (fee > 0) {
                require(tokenContract.transfer(feeRecipient, fee), "SplitForwarder: fee transfer failed");
                distributed += fee;
            }
        }
        
        uint256 remainingAmount = amount - fee;
        uint256 activeRecipients = 0;
        
        // Distribute to recipients
        for (uint256 i = 0; i < recipients.length; i++) {
            if (!recipients[i].active) continue;
            
            uint256 recipientAmount;
            
            // For the last active recipient, send remaining amount to avoid dust
            if (activeRecipients == _getActiveRecipientCount() - 1) {
                recipientAmount = remainingAmount - distributed + fee;
            } else {
                recipientAmount = (remainingAmount * recipients[i].bps) / totalBPS;
            }
            
            if (recipientAmount > 0) {
                require(
                    tokenContract.transfer(recipients[i].addr, recipientAmount),
                    "SplitForwarder: recipient transfer failed"
                );
                
                recipientReceived[recipients[i].addr][token] += recipientAmount;
                distributed += recipientAmount;
                
                emit RecipientPaid(
                    recipients[i].addr,
                    token,
                    recipientAmount,
                    recipients[i].name
                );
            }
            
            activeRecipients++;
        }
        
        totalForwarded[token] += amount;
        
        emit PaymentForwarded(
            token,
            sender,
            amount,
            activeRecipients,
            fee
        );
    }

    /**
     * @dev Internal function to distribute ETH
     */
    function _distributeETH(uint256 amount, address sender) internal {
        uint256 totalBPS = _getTotalActiveBPS();
        require(totalBPS > 0, "SplitForwarder: no active recipients");
        
        uint256 distributed = 0;
        uint256 fee = 0;
        
        // Calculate and transfer fee if applicable
        if (forwardingFee > 0 && feeRecipient != address(0)) {
            fee = (amount * forwardingFee) / MAX_BPS;
            if (fee > 0) {
                (bool success,) = feeRecipient.call{value: fee}("");
                require(success, "SplitForwarder: fee transfer failed");
                distributed += fee;
            }
        }
        
        uint256 remainingAmount = amount - fee;
        uint256 activeRecipients = 0;
        
        // Distribute to recipients
        for (uint256 i = 0; i < recipients.length; i++) {
            if (!recipients[i].active) continue;
            
            uint256 recipientAmount;
            
            // For the last active recipient, send remaining amount to avoid dust
            if (activeRecipients == _getActiveRecipientCount() - 1) {
                recipientAmount = remainingAmount - distributed + fee;
            } else {
                recipientAmount = (remainingAmount * recipients[i].bps) / totalBPS;
            }
            
            if (recipientAmount > 0) {
                (bool success,) = recipients[i].addr.call{value: recipientAmount}("");
                require(success, "SplitForwarder: ETH transfer failed");
                
                recipientReceived[recipients[i].addr][address(0)] += recipientAmount;
                distributed += recipientAmount;
                
                emit RecipientPaid(
                    recipients[i].addr,
                    address(0),
                    recipientAmount,
                    recipients[i].name
                );
            }
            
            activeRecipients++;
        }
        
        totalForwarded[address(0)] += amount;
        
        emit PaymentForwarded(
            address(0),
            sender,
            amount,
            activeRecipients,
            fee
        );
    }

    /**
     * @dev Set new recipients (only owner)
     */
    function setRecipients(
        address[] memory _addresses,
        uint16[] memory _bps,
        string[] memory _names
    ) external onlyOwner {
        require(_addresses.length == _bps.length, "SplitForwarder: length mismatch");
        require(_addresses.length == _names.length, "SplitForwarder: length mismatch");
        require(_addresses.length <= MAX_RECIPIENTS, "SplitForwarder: too many recipients");
        
        // Clear existing recipients
        delete recipients;
        
        _setRecipients(_addresses, _bps, _names);
    }

    /**
     * @dev Internal function to set recipients
     */
    function _setRecipients(
        address[] memory _addresses,
        uint16[] memory _bps,
        string[] memory _names
    ) internal {
        uint256 totalBPS = 0;
        
        for (uint256 i = 0; i < _addresses.length; i++) {
            require(_addresses[i] != address(0), "SplitForwarder: zero address");
            require(_bps[i] > 0, "SplitForwarder: zero basis points");
            
            recipients.push(Recipient({
                addr: _addresses[i],
                bps: _bps[i],
                name: _names[i],
                active: true
            }));
            
            totalBPS += _bps[i];
        }
        
        require(totalBPS <= MAX_BPS, "SplitForwarder: total BPS exceeds maximum");
        
        emit RecipientsUpdated(recipients.length, totalBPS);
    }

    /**
     * @dev Activate/deactivate a recipient
     */
    function setRecipientActive(uint256 index, bool active) external onlyOwner {
        require(index < recipients.length, "SplitForwarder: invalid index");
        recipients[index].active = active;
    }

    /**
     * @dev Set authorized forwarder
     */
    function setAuthorizedForwarder(address forwarder, bool authorized) external onlyOwner {
        authorizedForwarders[forwarder] = authorized;
        emit AuthorizedForwarderUpdate(forwarder, authorized);
    }

    /**
     * @dev Set forwarding fee and recipient
     */
    function setForwardingFee(uint256 _fee, address _feeRecipient) external onlyOwner {
        require(_fee <= 1000, "SplitForwarder: fee too high"); // Max 10%
        forwardingFee = _fee;
        feeRecipient = _feeRecipient;
        emit ForwardingFeeUpdate(_fee, _feeRecipient);
    }

    /**
     * @dev Set minimum forward amount
     */
    function setMinForwardAmount(uint256 _minAmount) external onlyOwner {
        minForwardAmount = _minAmount;
    }

    /**
     * @dev Emergency pause/unpause
     */
    function pause() external onlyOwner {
        _pause();
    }

    function unpause() external onlyOwner {
        _unpause();
    }

    /**
     * @dev View functions
     */
    function getRecipientsCount() external view returns (uint256) {
        return recipients.length;
    }

    function getActiveRecipientCount() external view returns (uint256) {
        return _getActiveRecipientCount();
    }

    function _getActiveRecipientCount() internal view returns (uint256 count) {
        for (uint256 i = 0; i < recipients.length; i++) {
            if (recipients[i].active) count++;
        }
    }

    function getTotalActiveBPS() external view returns (uint256) {
        return _getTotalActiveBPS();
    }

    function _getTotalActiveBPS() internal view returns (uint256 total) {
        for (uint256 i = 0; i < recipients.length; i++) {
            if (recipients[i].active) {
                total += recipients[i].bps;
            }
        }
    }

    function getRecipient(uint256 index) external view returns (
        address addr,
        uint16 bps,
        string memory name,
        bool active
    ) {
        require(index < recipients.length, "SplitForwarder: invalid index");
        Recipient memory recipient = recipients[index];
        return (recipient.addr, recipient.bps, recipient.name, recipient.active);
    }

    /**
     * @dev Emergency withdrawal (only owner)
     */
    function emergencyWithdraw(
        address token,
        address to,
        uint256 amount
    ) external onlyOwner {
        if (token == address(0)) {
            (bool success,) = to.call{value: amount}("");
            require(success, "SplitForwarder: ETH withdrawal failed");
        } else {
            IERC20(token).transfer(to, amount);
        }
    }

    /**
     * @dev Fallback function for direct ETH sends
     */
    receive() external payable {
        if (msg.value >= minForwardAmount && !paused()) {
            _distributeETH(msg.value, msg.sender);
        }
    }
}
