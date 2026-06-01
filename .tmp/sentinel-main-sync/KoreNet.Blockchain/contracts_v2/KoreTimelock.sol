// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/governance/TimelockController.sol";

/**
 * @title KoreTimelock
 * @notice Standard OpenZeppelin TimelockController wired up for KoreDAO.
 *         All governance-driven operations must transit through this timelock
 *         so the community has a minimum delay to react to any on-chain action.
 */
contract KoreTimelock is TimelockController {
    constructor(
        uint256 minDelay,
        address[] memory proposers,
        address[] memory executors,
        address admin
    ) TimelockController(minDelay, proposers, executors, admin) {}
}
