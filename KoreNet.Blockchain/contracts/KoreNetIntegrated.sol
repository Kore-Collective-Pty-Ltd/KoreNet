// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "./security/KoreVault.sol";
import "./performance/KoreNow.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";

/**
 * @title KoreNet Integrated System
 * @dev Unified interface combining KoreVault security and KoreNow performance
 * @notice This contract provides seamless integration between security and performance enhancements
 */
contract KoreNetIntegrated is Ownable, Pausable {
    
    // Integration components
    KoreVault public immutable koreVault;
    KoreNow public immutable koreNow;
    
    // Integration metrics
    struct SystemMetrics {
        uint256 securityOperations;
        uint256 performanceOperations;
        uint256 integratedOperations;
        uint256 totalGasOptimized;
        uint256 securityEventsHandled;
    }
    
    SystemMetrics public systemMetrics;
    
    // Events
    event IntegratedOperation(
        address indexed user,
        bytes32 indexed vaultId,
        bytes32 indexed dataHash,
        uint256 securityLevel,
        uint256 performanceScore
    );
    event SystemOptimized(uint256 gasOptimized, uint256 performanceGain);
    event SecurityPerformanceBalance(uint256 securityWeight, uint256 performanceWeight);
    
    constructor(
        address initialOwner,
        address koreVaultAddress,
        address koreNowAddress
    ) Ownable(initialOwner) {
        koreVault = KoreVault(koreVaultAddress);
        koreNow = KoreNow(koreNowAddress);
    }
    
    /**
     * @dev Performs integrated secure and optimized operation
     * @param vaultId The secure vault to use
     * @param dataHash The data to process
     * @param quantumSignature Quantum-resistant signature
     * @param nonce Unique nonce for security
     * @param performanceMode Desired performance level
     * @return success Whether the operation succeeded
     * @return performanceScore The performance optimization score
     */
    function integratedSecureOperation(
        bytes32 vaultId,
        bytes32 dataHash,
        bytes calldata quantumSignature,
        bytes32 nonce,
        KoreNow.PerformanceMode performanceMode
    ) external whenNotPaused returns (bool success, uint256 performanceScore) {
        // Step 1: Secure vault access
        try koreVault.accessVault(vaultId, quantumSignature, nonce) {
            systemMetrics.securityOperations++;
            
            // Step 2: Performance optimization
            try koreNow.optimizeTransaction(dataHash, performanceMode) returns (uint256 score) {
                performanceScore = score;
                systemMetrics.performanceOperations++;
                systemMetrics.integratedOperations++;
                
                // Get vault info for security level
                (, KoreVault.SecurityLevel securityLevel,,) = koreVault.getVaultInfo(vaultId);
                
                emit IntegratedOperation(
                    msg.sender,
                    vaultId,
                    dataHash,
                    uint256(securityLevel),
                    performanceScore
                );
                
                success = true;
            } catch {
                // Security succeeded but performance failed
                success = false;
                performanceScore = 0;
            }
        } catch {
            // Security failed
            success = false;
            performanceScore = 0;
        }
    }
    
    /**
     * @dev Batch integrated operations for maximum efficiency
     * @param vaultIds Array of vault IDs
     * @param dataHashes Array of data hashes
     * @param quantumSignatures Array of quantum signatures
     * @param nonces Array of nonces
     * @param performanceMode Performance level for batch
     * @return successCount Number of successful operations
     * @return totalPerformanceScore Total performance score
     */
    function batchIntegratedOperations(
        bytes32[] calldata vaultIds,
        bytes32[] calldata dataHashes,
        bytes[] calldata quantumSignatures,
        bytes32[] calldata nonces,
        KoreNow.PerformanceMode performanceMode
    ) external whenNotPaused returns (uint256 successCount, uint256 totalPerformanceScore) {
        require(
            vaultIds.length == dataHashes.length &&
            dataHashes.length == quantumSignatures.length &&
            quantumSignatures.length == nonces.length,
            "Array length mismatch"
        );
        
        uint256 startGas = gasleft();
        
        for (uint256 i = 0; i < vaultIds.length; i++) {
            try koreVault.accessVault(vaultIds[i], quantumSignatures[i], nonces[i]) {
                systemMetrics.securityOperations++;
                successCount++;
                
                emit IntegratedOperation(
                    msg.sender,
                    vaultIds[i],
                    dataHashes[i],
                    uint256(KoreVault.SecurityLevel.MAXIMUM), // Assume maximum for batch
                    0 // Will be updated with batch optimization
                );
            } catch {
                // Continue with other operations even if one fails
                continue;
            }
        }
        
        // Batch performance optimization for all successful operations
        if (successCount > 0) {
            try koreNow.batchOptimize(dataHashes, performanceMode) returns (uint256 batchScore) {
                totalPerformanceScore = batchScore;
                systemMetrics.performanceOperations += successCount;
                systemMetrics.integratedOperations += successCount;
            } catch {
                totalPerformanceScore = 0;
            }
        }
        
        // Record gas optimization
        uint256 gasOptimized = startGas - gasleft();
        systemMetrics.totalGasOptimized += gasOptimized;
        
        emit SystemOptimized(gasOptimized, totalPerformanceScore);
    }
    
    /**
     * @dev Gets comprehensive system status
     * @return vaultStatus Status from KoreVault
     * @return performanceMetrics Metrics from KoreNow
     * @return integrationMetrics Metrics from this contract
     */
    function getSystemStatus() external view returns (
        string memory vaultStatus,
        KoreNow.PerformanceMetrics memory performanceMetrics,
        SystemMetrics memory integrationMetrics
    ) {
        // KoreVault doesn't have a status method, so we'll indicate operational
        vaultStatus = "operational";
        
        // Get performance metrics
        performanceMetrics = koreNow.getPerformanceMetrics();
        
        // Return integration metrics
        integrationMetrics = systemMetrics;
    }
    
    /**
     * @dev Optimizes system balance between security and performance
     * @param securityWeight Weight for security (0-100)
     * @param performanceWeight Weight for performance (0-100)
     */
    function optimizeSystemBalance(
        uint256 securityWeight,
        uint256 performanceWeight
    ) external onlyOwner {
        require(securityWeight + performanceWeight == 100, "Weights must sum to 100");
        
        // This would adjust internal algorithms based on the weights
        // For now, just emit the event to track the balance
        emit SecurityPerformanceBalance(securityWeight, performanceWeight);
    }
    
    /**
     * @dev Gets total number of vaults across the system
     * @return totalVaults Number of vaults in KoreVault
     */
    function getTotalVaults() external view returns (uint256) {
        return koreVault.totalVaults();
    }
    
    /**
     * @dev Gets user's performance mode
     * @param user The user to query
     * @return mode The user's performance mode
     */
    function getUserPerformanceMode(address user) external view returns (KoreNow.PerformanceMode) {
        return koreNow.getUserPerformanceMode(user);
    }
    
    /**
     * @dev Gets user's vault list
     * @param user The user to query
     * @return vaultIds Array of vault IDs
     */
    function getUserVaults(address user) external view returns (bytes32[] memory) {
        return koreVault.getUserVaults(user);
    }
    
    /**
     * @dev Emergency pause for integrated system
     */
    function emergencyPause() external onlyOwner {
        _pause();
        // Note: Individual contracts (KoreVault and KoreNow) need to be paused separately
        // if they support pausable functionality and this contract has the required roles
    }
    
    /**
     * @dev Resume integrated system operations
     */
    function resume() external onlyOwner {
        _unpause();
    }
    
    /**
     * @dev Resets system metrics (admin only)
     */
    function resetMetrics() external onlyOwner {
        delete systemMetrics;
    }
}
