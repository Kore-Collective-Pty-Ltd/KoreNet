// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "./PrivateKoreLiquidityPair.sol";

/**
 * @title PrivateKoreLiquidityFactory
 * @notice Deploys and indexes private KoreNet liquidity pairs.
 */
contract PrivateKoreLiquidityFactory is AccessControl {
    bytes32 public constant PAIR_ADMIN_ROLE = keccak256("PAIR_ADMIN_ROLE");

    struct PairRecord {
        string pairKey;
        string pairSymbol;
        address pair;
        address baseToken;
        address quoteToken;
    }

    PairRecord[] private _pairs;
    mapping(bytes32 => address) public pairByKeyHash;

    event PairCreated(
        string indexed pairKey,
        string pairSymbol,
        address indexed pair,
        address indexed baseToken,
        address quoteToken
    );

    constructor(address admin) {
        require(admin != address(0), "PrivateFactory: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAIR_ADMIN_ROLE, admin);
        if (admin != msg.sender) {
            _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
            _grantRole(PAIR_ADMIN_ROLE, msg.sender);
        }
    }

    function createPair(
        string calldata pairKey,
        string calldata pairSymbol,
        address pairAdmin,
        address tokenA,
        address tokenB,
        uint16 feeBps
    ) external onlyRole(PAIR_ADMIN_ROLE) returns (address pair) {
        bytes32 keyHash = keccak256(bytes(pairKey));
        require(pairByKeyHash[keyHash] == address(0), "PrivateFactory: pair exists");

        PrivateKoreLiquidityPair deployed = new PrivateKoreLiquidityPair(
            pairAdmin,
            msg.sender,
            tokenA,
            tokenB,
            pairSymbol,
            feeBps
        );
        pair = address(deployed);

        pairByKeyHash[keyHash] = pair;
        _pairs.push(
            PairRecord({
                pairKey: pairKey,
                pairSymbol: pairSymbol,
                pair: pair,
                baseToken: tokenA,
                quoteToken: tokenB
            })
        );

        emit PairCreated(pairKey, pairSymbol, pair, tokenA, tokenB);
    }

    function pairCount() external view returns (uint256) {
        return _pairs.length;
    }

    function pairAt(uint256 index) external view returns (PairRecord memory) {
        return _pairs[index];
    }
}