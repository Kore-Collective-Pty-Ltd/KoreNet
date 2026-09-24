// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import "@openzeppelin/contracts/token/ERC721/extensions/ERC721URIStorage.sol";
import "@openzeppelin/contracts/token/ERC721/extensions/ERC721Burnable.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/utils/Base64.sol";
import "@openzeppelin/contracts/utils/Strings.sol";

/**
 * @title MasterWallet - Advanced tokenized metadata wallet system for KoreNet
 * @dev Manages 5 billion tokenized metadata JSON entries with on-chain storage
 * @author Kore Collective
 */
contract MasterWallet is ERC721, ERC721URIStorage, ERC721Burnable, Ownable, ReentrancyGuard, Pausable {
    using Strings for uint256;

    // Constants
    uint256 public constant MAX_SUPPLY = 5_000_000_000; // 5 billion tokens
    uint256 public constant BATCH_MINT_LIMIT = 1000; // Maximum tokens per batch mint
    uint256 public constant METADATA_SIZE_LIMIT = 10000; // Maximum metadata JSON size in bytes
    
    // State variables
    uint256 private _tokenIdCounter;
    mapping(uint256 => string) private _tokenMetadata; // On-chain metadata storage
    mapping(uint256 => bytes32) private _metadataHashes; // Metadata integrity hashes
    mapping(address => bool) public authorizedMinters;
    mapping(address => uint256) public userMintCounts;
    mapping(string => bool) private _metadataExists; // Prevent duplicate metadata
    
    // Wallet management
    struct WalletInfo {
        address owner;
        uint256 createdAt;
        uint256 tokenCount;
        bool isActive;
        string walletType; // "master", "child", "vault", etc.
    }
    
    mapping(address => WalletInfo) public wallets;
    mapping(address => uint256[]) public walletTokens; // Tokens owned by each wallet
    mapping(uint256 => address) public tokenWallets; // Wallet that minted each token
    
    uint256 public totalWallets;
    uint256 public mintingFee = 0.001 ether; // Fee per token mint
    address public feeRecipient;
    bool public publicMintEnabled = false;
    
    // Events
    event WalletCreated(address indexed wallet, string walletType, uint256 timestamp);
    event WalletDeactivated(address indexed wallet, uint256 timestamp);
    event MetadataTokenMinted(uint256 indexed tokenId, address indexed to, address indexed wallet, string metadataHash);
    event BatchMinted(address indexed to, uint256 startTokenId, uint256 quantity, address indexed wallet);
    event MintingFeeUpdated(uint256 newFee, address newRecipient);
    event AuthorizedMinterUpdated(address indexed minter, bool authorized);
    event PublicMintToggled(bool enabled);
    
    modifier onlyAuthorizedMinter() {
        require(
            authorizedMinters[msg.sender] || msg.sender == owner(),
            "MasterWallet: not authorized to mint"
        );
        _;
    }
    
    modifier validTokenId(uint256 tokenId) {
        require(_ownerOf(tokenId) != address(0), "MasterWallet: token does not exist");
        _;
    }
    
    modifier walletExists(address wallet) {
        require(wallets[wallet].owner != address(0), "MasterWallet: wallet does not exist");
        _;
    }

    constructor(
        string memory name,
        string memory symbol,
        address initialOwner,
        address _feeRecipient
    ) ERC721(name, symbol) Ownable() {
        feeRecipient = _feeRecipient;
        
        // Create master wallet for owner
        _createWallet(initialOwner, "master");
    }

    /**
     * @dev Create a new wallet
     */
    function createWallet(string memory walletType) external {
        require(bytes(walletType).length > 0, "MasterWallet: invalid wallet type");
        require(wallets[msg.sender].owner == address(0), "MasterWallet: wallet already exists");
        
        _createWallet(msg.sender, walletType);
    }

    /**
     * @dev Internal function to create wallet
     */
    function _createWallet(address walletOwner, string memory walletType) internal {
        wallets[walletOwner] = WalletInfo({
            owner: walletOwner,
            createdAt: block.timestamp,
            tokenCount: 0,
            isActive: true,
            walletType: walletType
        });
        
        totalWallets++;
        
        emit WalletCreated(walletOwner, walletType, block.timestamp);
    }

    /**
     * @dev Mint a single metadata token
     */
    function mintMetadataToken(
        address to,
        string memory metadataJson
    ) external payable whenNotPaused nonReentrant returns (uint256) {
        require(
            publicMintEnabled || authorizedMinters[msg.sender] || msg.sender == owner(),
            "MasterWallet: minting not authorized"
        );
        require(to != address(0), "MasterWallet: cannot mint to zero address");
        require(_tokenIdCounter < MAX_SUPPLY, "MasterWallet: max supply reached");
        require(bytes(metadataJson).length <= METADATA_SIZE_LIMIT, "MasterWallet: metadata too large");
        require(bytes(metadataJson).length > 0, "MasterWallet: empty metadata");
        
        // Check minting fee
        if (msg.sender != owner() && mintingFee > 0) {
            require(msg.value >= mintingFee, "MasterWallet: insufficient minting fee");
        }
        
        // Ensure wallet exists
        if (wallets[to].owner == address(0)) {
            _createWallet(to, "child");
        }
        require(wallets[to].isActive, "MasterWallet: wallet is deactivated");
        
        // Generate metadata hash for uniqueness check
        bytes32 metadataHash = keccak256(abi.encodePacked(metadataJson));
        string memory hashString = _bytesToHexString(abi.encodePacked(metadataHash));
        require(!_metadataExists[hashString], "MasterWallet: metadata already exists");
        
        _tokenIdCounter++;
        uint256 tokenId = _tokenIdCounter;
        
        // Store metadata and hash
        _tokenMetadata[tokenId] = metadataJson;
        _metadataHashes[tokenId] = metadataHash;
        _metadataExists[hashString] = true;
        
        // Mint token
        _safeMint(to, tokenId);
        
        // Update wallet tracking
        walletTokens[to].push(tokenId);
        tokenWallets[tokenId] = to;
        wallets[to].tokenCount++;
        userMintCounts[to]++;
        
        // Generate and set token URI
        string memory generatedTokenURI = _generateTokenURI(tokenId, metadataJson);
        _setTokenURI(tokenId, generatedTokenURI);
        
        // Transfer minting fee
        if (msg.value > 0 && feeRecipient != address(0)) {
            (bool success,) = feeRecipient.call{value: msg.value}("");
            require(success, "MasterWallet: fee transfer failed");
        }
        
        emit MetadataTokenMinted(tokenId, to, to, hashString);
        
        return tokenId;
    }

    /**
     * @dev Batch mint multiple metadata tokens
     */
    function batchMintMetadataTokens(
        address to,
        string[] memory metadataJsonArray
    ) external payable whenNotPaused nonReentrant onlyAuthorizedMinter returns (uint256[] memory) {
        require(to != address(0), "MasterWallet: cannot mint to zero address");
        require(metadataJsonArray.length > 0, "MasterWallet: empty metadata array");
        require(metadataJsonArray.length <= BATCH_MINT_LIMIT, "MasterWallet: batch too large");
        require(
            _tokenIdCounter + metadataJsonArray.length <= MAX_SUPPLY,
            "MasterWallet: would exceed max supply"
        );
        
        // Check total minting fee
        uint256 totalFee = mintingFee * metadataJsonArray.length;
        if (msg.sender != owner() && totalFee > 0) {
            require(msg.value >= totalFee, "MasterWallet: insufficient total minting fee");
        }
        
        // Ensure wallet exists
        if (wallets[to].owner == address(0)) {
            _createWallet(to, "child");
        }
        require(wallets[to].isActive, "MasterWallet: wallet is deactivated");
        
        uint256[] memory tokenIds = new uint256[](metadataJsonArray.length);
        uint256 startTokenId = _tokenIdCounter + 1;
        
        for (uint256 i = 0; i < metadataJsonArray.length; i++) {
            string memory metadataJson = metadataJsonArray[i];
            require(bytes(metadataJson).length <= METADATA_SIZE_LIMIT, "MasterWallet: metadata too large");
            require(bytes(metadataJson).length > 0, "MasterWallet: empty metadata");
            
            // Generate metadata hash for uniqueness check
            bytes32 metadataHash = keccak256(abi.encodePacked(metadataJson));
            string memory hashString = _bytesToHexString(abi.encodePacked(metadataHash));
            require(!_metadataExists[hashString], "MasterWallet: duplicate metadata in batch");
            
            _tokenIdCounter++;
            uint256 tokenId = _tokenIdCounter;
            tokenIds[i] = tokenId;
            
            // Store metadata and hash
            _tokenMetadata[tokenId] = metadataJson;
            _metadataHashes[tokenId] = metadataHash;
            _metadataExists[hashString] = true;
            
            // Mint token
            _safeMint(to, tokenId);
            
            // Update wallet tracking
            walletTokens[to].push(tokenId);
            tokenWallets[tokenId] = to;
            
            // Generate and set token URI
            string memory generatedTokenURI = _generateTokenURI(tokenId, metadataJson);
            _setTokenURI(tokenId, generatedTokenURI);
        }
        
        // Update wallet info
        wallets[to].tokenCount += metadataJsonArray.length;
        userMintCounts[to] += metadataJsonArray.length;
        
        // Transfer minting fee
        if (msg.value > 0 && feeRecipient != address(0)) {
            (bool success,) = feeRecipient.call{value: msg.value}("");
            require(success, "MasterWallet: fee transfer failed");
        }
        
        emit BatchMinted(to, startTokenId, metadataJsonArray.length, to);
        
        return tokenIds;
    }

    /**
     * @dev Generate token URI from metadata JSON
     */
    function _generateTokenURI(uint256 tokenId, string memory metadataJson) internal pure returns (string memory) {
        string memory json = Base64.encode(
            bytes(
                string(
                    abi.encodePacked(
                        '{"name": "KoreNet Metadata Token #',
                        tokenId.toString(),
                        '", "description": "Tokenized metadata for KoreNet ecosystem", "metadata": ',
                        metadataJson,
                        ', "tokenId": ',
                        tokenId.toString(),
                        '}'
                    )
                )
            )
        );
        
        return string(abi.encodePacked("data:application/json;base64,", json));
    }

    /**
     * @dev Get token metadata
     */
    function getTokenMetadata(uint256 tokenId) external view validTokenId(tokenId) returns (string memory) {
        return _tokenMetadata[tokenId];
    }

    /**
     * @dev Get token metadata hash
     */
    function getTokenMetadataHash(uint256 tokenId) external view validTokenId(tokenId) returns (bytes32) {
        return _metadataHashes[tokenId];
    }

    /**
     * @dev Get wallet information
     */
    function getWalletInfo(address wallet) external view walletExists(wallet) returns (WalletInfo memory) {
        return wallets[wallet];
    }

    /**
     * @dev Get tokens owned by wallet
     */
    function getWalletTokens(address wallet) external view walletExists(wallet) returns (uint256[] memory) {
        return walletTokens[wallet];
    }

    /**
     * @dev Get wallet tokens with pagination
     */
    function getWalletTokensPaginated(
        address wallet,
        uint256 offset,
        uint256 limit
    ) external view walletExists(wallet) returns (uint256[] memory, uint256) {
        uint256[] storage allTokens = walletTokens[wallet];
        uint256 totalTokens = allTokens.length;
        
        if (offset >= totalTokens) {
            return (new uint256[](0), totalTokens);
        }
        
        uint256 end = offset + limit;
        if (end > totalTokens) {
            end = totalTokens;
        }
        
        uint256[] memory tokens = new uint256[](end - offset);
        for (uint256 i = offset; i < end; i++) {
            tokens[i - offset] = allTokens[i];
        }
        
        return (tokens, totalTokens);
    }

    /**
     * @dev Deactivate a wallet (only owner)
     */
    function deactivateWallet(address wallet) external onlyOwner walletExists(wallet) {
        wallets[wallet].isActive = false;
        emit WalletDeactivated(wallet, block.timestamp);
    }

    /**
     * @dev Reactivate a wallet (only owner)
     */
    function reactivateWallet(address wallet) external onlyOwner walletExists(wallet) {
        wallets[wallet].isActive = true;
    }

    /**
     * @dev Set authorized minter
     */
    function setAuthorizedMinter(address minter, bool authorized) external onlyOwner {
        authorizedMinters[minter] = authorized;
        emit AuthorizedMinterUpdated(minter, authorized);
    }

    /**
     * @dev Set minting fee
     */
    function setMintingFee(uint256 _mintingFee, address _feeRecipient) external onlyOwner {
        mintingFee = _mintingFee;
        feeRecipient = _feeRecipient;
        emit MintingFeeUpdated(_mintingFee, _feeRecipient);
    }

    /**
     * @dev Toggle public minting
     */
    function togglePublicMint(bool enabled) external onlyOwner {
        publicMintEnabled = enabled;
        emit PublicMintToggled(enabled);
    }

    /**
     * @dev Pause contract
     */
    function pause() external onlyOwner {
        _pause();
    }

    /**
     * @dev Unpause contract
     */
    function unpause() external onlyOwner {
        _unpause();
    }

    /**
     * @dev Get contract statistics
     */
    function getContractStats() external view returns (
        uint256 currentSupply,
        uint256 maxSupply,
        uint256 totalWalletsCount,
        uint256 mintingFeeAmount,
        bool publicMinting,
        bool contractPaused
    ) {
        return (
            _tokenIdCounter,
            MAX_SUPPLY,
            totalWallets,
            mintingFee,
            publicMintEnabled,
            paused()
        );
    }

    /**
     * @dev Convert bytes to hex string
     */
    function _bytesToHexString(bytes memory data) internal pure returns (string memory) {
        bytes memory alphabet = "0123456789abcdef";
        bytes memory str = new bytes(2 + data.length * 2);
        str[0] = "0";
        str[1] = "x";
        for (uint256 i = 0; i < data.length; i++) {
            str[2 + i * 2] = alphabet[uint256(uint8(data[i] >> 4))];
            str[3 + i * 2] = alphabet[uint256(uint8(data[i] & 0x0f))];
        }
        return string(str);
    }

    /**
     * @dev Emergency withdrawal
     */
    function emergencyWithdraw() external onlyOwner {
        uint256 balance = address(this).balance;
        require(balance > 0, "MasterWallet: no balance to withdraw");
        
        (bool success,) = owner().call{value: balance}("");
        require(success, "MasterWallet: withdrawal failed");
    }

    /**
     * @dev Custom burn function with metadata cleanup
     */
    function _beforeTokenTransfer(
        address from,
        address to,
        uint256 firstTokenId,
        uint256 batchSize
    ) internal override(ERC721) {
        super._beforeTokenTransfer(from, to, firstTokenId, batchSize);
        uint256 tokenId = firstTokenId;

        // Handle burn case (to == address(0))
        if (to == address(0) && from != address(0)) {
            // Clean up metadata
            delete _tokenMetadata[tokenId];
            delete _metadataHashes[tokenId];
            
            // Update wallet tracking
            address tokenWallet = tokenWallets[tokenId];
            if (tokenWallet != address(0)) {
                wallets[tokenWallet].tokenCount--;
                
                // Remove from wallet tokens array
                uint256[] storage tokens = walletTokens[tokenWallet];
                for (uint256 i = 0; i < tokens.length; i++) {
                    if (tokens[i] == tokenId) {
                        tokens[i] = tokens[tokens.length - 1];
                        tokens.pop();
                        break;
                    }
                }
            }
        }
    }

    function _burn(uint256 tokenId) internal override(ERC721, ERC721URIStorage) {
        super._burn(tokenId);
    }

    function tokenURI(uint256 tokenId) public view override(ERC721, ERC721URIStorage) returns (string memory) {
        return super.tokenURI(tokenId);
    }

    function supportsInterface(bytes4 interfaceId) public view override(ERC721, ERC721URIStorage) returns (bool) {
        return super.supportsInterface(interfaceId);
    }

    /**
     * @dev Receive function to accept ETH
     */
    receive() external payable {}
}
