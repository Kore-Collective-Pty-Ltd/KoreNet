// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";

/**
 * @title PrivateKoreLiquidityPair
 * @notice Minimal constant-product AMM pair with admin-gated liquidity and
 *         trader whitelisting for private-market swaps.
 */
contract PrivateKoreLiquidityPair is AccessControl, Pausable, ReentrancyGuard {
    using SafeERC20 for IERC20;

    bytes32 public constant LIQUIDITY_ADMIN_ROLE = keccak256("LIQUIDITY_ADMIN_ROLE");
    bytes32 public constant TRADER_ROLE = keccak256("TRADER_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    IERC20 public immutable token0;
    IERC20 public immutable token1;
    string public pairSymbol;

    uint256 public reserve0;
    uint256 public reserve1;
    uint16 public feeBps;

    event LiquidityAdded(address indexed operator, uint256 amount0, uint256 amount1);
    event LiquidityRemoved(
        address indexed operator,
        address indexed recipient,
        uint256 amount0,
        uint256 amount1
    );
    event Swap(
        address indexed trader,
        address indexed inputToken,
        uint256 amountIn,
        uint256 amountOut,
        address recipient
    );
    event TraderAccessUpdated(address indexed trader, bool allowed);
    event FeeUpdated(uint16 oldFeeBps, uint16 newFeeBps);

    constructor(
        address admin,
        address bootstrapAdmin,
        address tokenA,
        address tokenB,
        string memory symbol_,
        uint16 feeBps_
    ) {
        require(admin != address(0), "PrivatePair: admin=0");
        require(tokenA != address(0) && tokenB != address(0), "PrivatePair: token=0");
        require(tokenA != tokenB, "PrivatePair: identical tokens");
        require(feeBps_ <= 1000, "PrivatePair: fee too high");

        (address ordered0, address ordered1) = tokenA < tokenB
            ? (tokenA, tokenB)
            : (tokenB, tokenA);

        token0 = IERC20(ordered0);
        token1 = IERC20(ordered1);
        pairSymbol = symbol_;
        feeBps = feeBps_;

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(LIQUIDITY_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);

        if (bootstrapAdmin != address(0) && bootstrapAdmin != admin) {
            _grantRole(DEFAULT_ADMIN_ROLE, bootstrapAdmin);
            _grantRole(LIQUIDITY_ADMIN_ROLE, bootstrapAdmin);
            _grantRole(PAUSER_ROLE, bootstrapAdmin);
        }
    }

    function setTraderAccess(address trader, bool allowed)
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
    {
        require(trader != address(0), "PrivatePair: trader=0");
        if (allowed) {
            _grantRole(TRADER_ROLE, trader);
        } else {
            _revokeRole(TRADER_ROLE, trader);
        }
        emit TraderAccessUpdated(trader, allowed);
    }

    function setFeeBps(uint16 newFeeBps) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(newFeeBps <= 1000, "PrivatePair: fee too high");
        emit FeeUpdated(feeBps, newFeeBps);
        feeBps = newFeeBps;
    }

    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }

    function addLiquidity(uint256 amount0, uint256 amount1)
        external
        nonReentrant
        whenNotPaused
        onlyRole(LIQUIDITY_ADMIN_ROLE)
    {
        require(amount0 > 0 && amount1 > 0, "PrivatePair: zero liquidity");

        token0.safeTransferFrom(msg.sender, address(this), amount0);
        token1.safeTransferFrom(msg.sender, address(this), amount1);

        reserve0 += amount0;
        reserve1 += amount1;
        emit LiquidityAdded(msg.sender, amount0, amount1);
    }

    function removeLiquidity(
        address recipient,
        uint256 amount0,
        uint256 amount1
    ) external nonReentrant onlyRole(LIQUIDITY_ADMIN_ROLE) {
        require(recipient != address(0), "PrivatePair: recipient=0");
        require(amount0 <= reserve0 && amount1 <= reserve1, "PrivatePair: insufficient reserve");

        reserve0 -= amount0;
        reserve1 -= amount1;

        token0.safeTransfer(recipient, amount0);
        token1.safeTransfer(recipient, amount1);
        emit LiquidityRemoved(msg.sender, recipient, amount0, amount1);
    }

    function quote(address inputToken, uint256 amountIn) public view returns (uint256 amountOut) {
        require(amountIn > 0, "PrivatePair: amount=0");

        bool zeroForOne = inputToken == address(token0);
        require(zeroForOne || inputToken == address(token1), "PrivatePair: invalid token");

        uint256 reserveIn = zeroForOne ? reserve0 : reserve1;
        uint256 reserveOut = zeroForOne ? reserve1 : reserve0;
        require(reserveIn > 0 && reserveOut > 0, "PrivatePair: empty reserves");

        uint256 amountInWithFee = amountIn * (10_000 - feeBps);
        amountOut = (reserveOut * amountInWithFee) / ((reserveIn * 10_000) + amountInWithFee);
    }

    function swapExactInput(
        address inputToken,
        uint256 amountIn,
        uint256 minAmountOut,
        address recipient
    ) external nonReentrant whenNotPaused onlyRole(TRADER_ROLE) returns (uint256 amountOut) {
        require(recipient != address(0), "PrivatePair: recipient=0");

        bool zeroForOne = inputToken == address(token0);
        require(zeroForOne || inputToken == address(token1), "PrivatePair: invalid token");

        amountOut = quote(inputToken, amountIn);
        require(amountOut >= minAmountOut, "PrivatePair: slippage");

        IERC20 input = zeroForOne ? token0 : token1;
        IERC20 output = zeroForOne ? token1 : token0;

        input.safeTransferFrom(msg.sender, address(this), amountIn);
        output.safeTransfer(recipient, amountOut);

        if (zeroForOne) {
            reserve0 += amountIn;
            reserve1 -= amountOut;
        } else {
            reserve1 += amountIn;
            reserve0 -= amountOut;
        }

        emit Swap(msg.sender, inputToken, amountIn, amountOut, recipient);
    }
}