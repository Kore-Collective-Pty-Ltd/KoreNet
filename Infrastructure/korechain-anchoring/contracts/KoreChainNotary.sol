// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title KoreChainNotary
/// @notice Minimal anchoring contract for KoreNet governance documents.
contract KoreChainNotary {
    struct AnchorRecord {
        bytes32 rootHash;
        string refId;
        string metaJsonCid;
        uint256 anchoredAt;
        address anchoredBy;
    }

    event DocumentSetAnchored(bytes32 indexed rootHash, string refId, string metaJsonCid, address anchoredBy);

    mapping(bytes32 => AnchorRecord) public anchorsByRoot;
    mapping(string => bytes32) public latestRootByRefId;

    function anchorDocumentSet(bytes32 rootHash, string memory refId, string memory metaJsonCid) external {
        require(rootHash != bytes32(0), "Invalid root hash");

        AnchorRecord memory rec = AnchorRecord({
            rootHash: rootHash,
            refId: refId,
            metaJsonCid: metaJsonCid,
            anchoredAt: block.timestamp,
            anchoredBy: msg.sender
        });

        anchorsByRoot[rootHash] = rec;
        latestRootByRefId[refId] = rootHash;

        emit DocumentSetAnchored(rootHash, refId, metaJsonCid, msg.sender);
    }
}
