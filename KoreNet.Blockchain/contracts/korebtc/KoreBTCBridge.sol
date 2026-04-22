// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts/utils/cryptography/MessageHashUtils.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

import "./WrappedKoreBTC.sol";

/**
 * @title KoreBTCBridge
 * @notice EVM-side bridge to the sovereign KoreBTC signet chain.
 *
 *         Peg-in: the KoreBTC federation watches the signet chain; when a
 *         user sends native sats to the federation P2WSH deposit address,
 *         each federation signer signs an attestation
 *         ``keccak256(abi.encode(PEG_IN_DOMAIN, chainId, bridgeAddr,
 *         btcTxId, btcVout, recipient, satoshis))``.  The bridge accepts
 *         the peg-in once ``threshold`` distinct signer attestations over
 *         that hash are collected; it mints ``satoshis`` wKBTC to
 *         ``recipient`` and marks the (txId, vout) as consumed.
 *
 *         Peg-out: the user calls ``requestPegOut`` specifying the native
 *         KoreBTC destination; the bridge burns their wKBTC immediately,
 *         emits a ``PegOutRequested`` event keyed by a monotonic
 *         ``pegOutId``, and waits for the federation to broadcast the
 *         native release on signet.  Federation then signs a settlement
 *         attestation that references the ``pegOutId`` + native
 *         ``btcTxId``; the bridge records it as ``SettledPegOut``.
 *
 *         Every federation signer is a Bitcoin/secp256k1 key; for EVM
 *         verification they submit the same signer set as Ethereum
 *         EOAs with pre-registered EVM addresses (one-to-one).
 *
 *         Double-spend protection:
 *           - ``usedDeposits[keccak256(btcTxId, btcVout)]`` — one peg-in
 *             per native UTXO.
 *           - ``pegOutSettled[pegOutId]`` — one settlement per request.
 *           - ``usedAttestationNonces[hash]`` — replay protection across
 *             all attestation types.
 *
 *         Upgradability: none.  Federation rotation is done by revoking
 *         + granting SIGNER_ROLE; ``threshold`` is changed by the admin.
 */
contract KoreBTCBridge is Pausable, ReentrancyGuard, AccessControl {
    using ECDSA for bytes32;
    using MessageHashUtils for bytes32;

    // ── roles ──────────────────────────────────────────────────────────────
    bytes32 public constant PAUSER_ROLE  = keccak256("PAUSER_ROLE");
    bytes32 public constant SIGNER_ROLE  = keccak256("SIGNER_ROLE");
    bytes32 public constant RELAYER_ROLE = keccak256("RELAYER_ROLE");

    // domain separators — prefixed into every attestation hash.
    bytes32 private constant _PEG_IN_DOMAIN  = keccak256("KOREBTC_BRIDGE_PEG_IN_V1");
    bytes32 private constant _PEG_OUT_DOMAIN = keccak256("KOREBTC_BRIDGE_PEG_OUT_V1");

    // ── state ─────────────────────────────────────────────────────────────
    WrappedKoreBTC public immutable wKBTC;
    uint256 public threshold;           // M in M-of-N federation quorum
    uint256 public signerCount;         // N, kept in sync with SIGNER_ROLE grants
    uint256 public nextPegOutId;        // monotonic counter

    struct PegInRecord {
        bytes32 btcTxId;
        uint32  btcVout;
        address recipient;
        uint256 satoshis;
        uint256 blockTimestamp;
    }

    struct PegOutRequest {
        address requester;
        string  btcDestination;   // bech32 signet address
        uint256 satoshis;
        uint256 requestedAt;
        bool    settled;
        bytes32 settlementBtcTxId;
    }

    mapping(bytes32 => PegInRecord)      public pegIns;           // key = H(txId,vout)
    mapping(bytes32 => bool)             public usedDeposits;     // same key as above
    mapping(uint256 => PegOutRequest)    public pegOuts;
    mapping(bytes32 => bool)             public usedAttestationNonces;

    // ── events ────────────────────────────────────────────────────────────
    event FederationThresholdSet(uint256 threshold, uint256 signerCount);
    event SignerAdded(address indexed signer);
    event SignerRemoved(address indexed signer);
    event PegIn(
        bytes32 indexed depositKey,
        address indexed recipient,
        uint256 satoshis,
        bytes32 btcTxId,
        uint32  btcVout
    );
    event PegOutRequested(
        uint256 indexed pegOutId,
        address indexed requester,
        string  btcDestination,
        uint256 satoshis
    );
    event PegOutSettled(
        uint256 indexed pegOutId,
        bytes32 indexed settlementBtcTxId,
        address indexed relayer
    );

    // ── constructor ───────────────────────────────────────────────────────
    constructor(address wKBTCAddr, address admin, uint256 initialThreshold) {
        require(wKBTCAddr != address(0), "bridge: wKBTC=0");
        require(admin != address(0), "bridge: admin=0");
        require(initialThreshold > 0, "bridge: threshold=0");
        wKBTC = WrappedKoreBTC(wKBTCAddr);
        threshold = initialThreshold;
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
    }

    // ── admin: federation management ───────────────────────────────────────
    function addSigner(address signer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(signer != address(0), "bridge: signer=0");
        require(!hasRole(SIGNER_ROLE, signer), "bridge: already signer");
        _grantRole(SIGNER_ROLE, signer);
        signerCount += 1;
        emit SignerAdded(signer);
    }

    function removeSigner(address signer) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(hasRole(SIGNER_ROLE, signer), "bridge: not signer");
        _revokeRole(SIGNER_ROLE, signer);
        signerCount -= 1;
        require(threshold <= signerCount, "bridge: threshold>signerCount");
        emit SignerRemoved(signer);
    }

    function setThreshold(uint256 newThreshold) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(newThreshold > 0, "bridge: threshold=0");
        require(newThreshold <= signerCount, "bridge: threshold>signerCount");
        threshold = newThreshold;
        emit FederationThresholdSet(newThreshold, signerCount);
    }

    // ── peg-in ────────────────────────────────────────────────────────────
    function pegInDepositKey(bytes32 btcTxId, uint32 btcVout) public pure returns (bytes32) {
        return keccak256(abi.encode(btcTxId, btcVout));
    }

    function pegInDigest(
        bytes32 btcTxId,
        uint32  btcVout,
        address recipient,
        uint256 satoshis
    ) public view returns (bytes32) {
        return keccak256(
            abi.encode(
                _PEG_IN_DOMAIN,
                block.chainid,
                address(this),
                btcTxId,
                btcVout,
                recipient,
                satoshis
            )
        );
    }

    /// @notice Submit a federation-attested KoreBTC deposit.
    /// @param signatures  One 65-byte EVM signature per federation signer
    ///                    over ``pegInDigest``.  Must contain at least
    ///                    ``threshold`` distinct signer-role addresses.
    function submitPegIn(
        bytes32 btcTxId,
        uint32  btcVout,
        address recipient,
        uint256 satoshis,
        bytes[] calldata signatures
    )
        external
        whenNotPaused
        nonReentrant
        onlyRole(RELAYER_ROLE)
    {
        require(recipient != address(0), "bridge: recipient=0");
        require(satoshis > 0, "bridge: zero-satoshis");
        bytes32 depositKey = pegInDepositKey(btcTxId, btcVout);
        require(!usedDeposits[depositKey], "bridge: deposit-used");

        bytes32 digest = pegInDigest(btcTxId, btcVout, recipient, satoshis);
        _verifyFederationQuorum(digest, signatures);

        usedDeposits[depositKey] = true;
        pegIns[depositKey] = PegInRecord({
            btcTxId: btcTxId,
            btcVout: btcVout,
            recipient: recipient,
            satoshis: satoshis,
            blockTimestamp: block.timestamp
        });

        wKBTC.bridgeMint(recipient, satoshis);
        emit PegIn(depositKey, recipient, satoshis, btcTxId, btcVout);
    }

    // ── peg-out ───────────────────────────────────────────────────────────
    function requestPegOut(string calldata btcDestination, uint256 satoshis)
        external
        whenNotPaused
        nonReentrant
        returns (uint256 pegOutId)
    {
        require(bytes(btcDestination).length > 0, "bridge: btc-dest empty");
        require(satoshis > 0, "bridge: zero-satoshis");
        require(wKBTC.balanceOf(msg.sender) >= satoshis, "bridge: insufficient");

        pegOutId = ++nextPegOutId;
        pegOuts[pegOutId] = PegOutRequest({
            requester: msg.sender,
            btcDestination: btcDestination,
            satoshis: satoshis,
            requestedAt: block.timestamp,
            settled: false,
            settlementBtcTxId: bytes32(0)
        });

        wKBTC.bridgeBurn(msg.sender, satoshis);
        emit PegOutRequested(pegOutId, msg.sender, btcDestination, satoshis);
    }

    function pegOutDigest(uint256 pegOutId, bytes32 settlementBtcTxId)
        public
        view
        returns (bytes32)
    {
        return keccak256(
            abi.encode(
                _PEG_OUT_DOMAIN,
                block.chainid,
                address(this),
                pegOutId,
                settlementBtcTxId
            )
        );
    }

    /// @notice Federation attests that it released native sats for ``pegOutId``
    ///         in the KoreBTC transaction ``settlementBtcTxId``.
    function settlePegOut(
        uint256 pegOutId,
        bytes32 settlementBtcTxId,
        bytes[] calldata signatures
    )
        external
        whenNotPaused
        nonReentrant
        onlyRole(RELAYER_ROLE)
    {
        PegOutRequest storage req = pegOuts[pegOutId];
        require(req.requester != address(0), "bridge: unknown pegOut");
        require(!req.settled, "bridge: already settled");
        require(settlementBtcTxId != bytes32(0), "bridge: settlementTx=0");

        bytes32 digest = pegOutDigest(pegOutId, settlementBtcTxId);
        _verifyFederationQuorum(digest, signatures);

        req.settled = true;
        req.settlementBtcTxId = settlementBtcTxId;
        emit PegOutSettled(pegOutId, settlementBtcTxId, msg.sender);
    }

    // ── internal: quorum signature verification ────────────────────────────
    function _verifyFederationQuorum(bytes32 digest, bytes[] calldata signatures) internal {
        require(threshold > 0, "bridge: threshold unset");
        require(signatures.length >= threshold, "bridge: too few sigs");
        // replay protection at the per-digest level (a given attestation hash
        // can be consumed at most once).
        require(!usedAttestationNonces[digest], "bridge: digest-replay");

        // Compute eth_signedMessageHash once.  Signers produce standard
        // personal_sign over ``digest``.
        bytes32 ethHash = digest.toEthSignedMessageHash();

        address[] memory seen = new address[](signatures.length);
        uint256 validCount = 0;
        for (uint256 i = 0; i < signatures.length; i++) {
            address signer = ethHash.recover(signatures[i]);
            require(hasRole(SIGNER_ROLE, signer), "bridge: bad-signer");
            for (uint256 j = 0; j < validCount; j++) {
                require(seen[j] != signer, "bridge: dup-signer");
            }
            seen[validCount] = signer;
            validCount += 1;
        }
        require(validCount >= threshold, "bridge: threshold-not-met");
        usedAttestationNonces[digest] = true;
    }

    // ── pausing ───────────────────────────────────────────────────────────
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }
}
