// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title WrappedAsset
 * @notice Generic wrapped-asset ERC20 used by the Kore lock/mint bridge on the
 *         destination side of a cross-chain corridor. One deployment per
 *         (origin chain id, origin token) pair, owned by the corresponding
 *         LockMintBridge contract via BRIDGE_ROLE.
 *
 *         Supply invariant: totalSupply() at any time equals the total amount
 *         of the origin asset currently escrowed in the corresponding
 *         EscrowVault on the origin chain, modulo in-flight peg-ins/outs the
 *         bridge has not yet finalised. Operators MUST NOT grant BRIDGE_ROLE
 *         to anything other than the paired LockMintBridge.
 *
 *         Decimals are pinned at construction to match the origin asset so
 *         value is preserved 1:1 across chains; no normalisation is done
 *         inside the token itself.
 */
contract WrappedAsset is ERC20, AccessControl {
    bytes32 public constant BRIDGE_ROLE = keccak256("BRIDGE_ROLE");

    uint8 private immutable _decimals;

    /// @notice Origin-chain EIP-155 chain id for the backing asset.
    uint256 public immutable originChainId;

    /// @notice Origin-chain token address (address(0) = native coin).
    address public immutable originToken;

    event BridgeMint(address indexed to, uint256 amount);
    event BridgeBurn(address indexed from, uint256 amount);

    constructor(
        string memory name_,
        string memory symbol_,
        uint8 decimals_,
        uint256 originChainId_,
        address originToken_,
        address admin
    ) ERC20(name_, symbol_) {
        require(admin != address(0), "wAsset: admin=0");
        require(originChainId_ != 0, "wAsset: originChainId=0");
        _decimals = decimals_;
        originChainId = originChainId_;
        originToken = originToken_;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
    }

    function decimals() public view override returns (uint8) {
        return _decimals;
    }

    function bridgeMint(address to, uint256 amount) external onlyRole(BRIDGE_ROLE) {
        _mint(to, amount);
        emit BridgeMint(to, amount);
    }

    /// @notice Burn tokens held directly on the bridge (used during burn-for-unlock).
    ///         The bridge MUST pull the user's tokens to itself before calling
    ///         this so the accounting remains transparent on-chain.
    function bridgeBurn(address from, uint256 amount) external onlyRole(BRIDGE_ROLE) {
        _burn(from, amount);
        emit BridgeBurn(from, amount);
    }
}
