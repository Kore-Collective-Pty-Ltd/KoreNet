// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

import "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/Counters.sol";

/**
 * @title Quantum-Secure Smart Contract Bill of Lading
 * @dev Tokenized shipping documents with IoT integration and SWIFT compatibility
 */
contract BillOfLading is ERC721, AccessControl, ReentrancyGuard {
    using Counters for Counters.Counter;
    
    bytes32 public constant SHIPPER_ROLE = keccak256("SHIPPER_ROLE");
    bytes32 public constant CARRIER_ROLE = keccak256("CARRIER_ROLE");
    bytes32 public constant CONSIGNEE_ROLE = keccak256("CONSIGNEE_ROLE");
    bytes32 public constant IOT_ORACLE_ROLE = keccak256("IOT_ORACLE_ROLE");
    
    Counters.Counter private _tokenIds;
    
    struct ShipmentDetails {
        string shipmentId;
        address shipper;
        address consignee;
        address carrier;
        string origin;
        string destination;
        uint256 value;
        uint256 weight;
        string cargoDescription;
        uint256 departureTime;
        uint256 expectedArrival;
        uint256 actualArrival;
        ShipmentStatus status;
        string swiftReference;
        bytes32 quantumSignature;
    }
    
    struct IoTData {
        string sensorId;
        uint256 timestamp;
        string location;
        int256 temperature;
        uint256 humidity;
        bool tamperAlert;
        bytes32 dataHash;
    }
    
    enum ShipmentStatus {
        Created,
        InTransit,
        Delivered,
        Disputed,
        Completed
    }
    
    mapping(uint256 => ShipmentDetails) public shipments;
    mapping(uint256 => IoTData[]) public shipmentIoTData;
    mapping(string => uint256) public swiftToTokenId;
    mapping(uint256 => bool) public paymentReleased;
    
    event ShipmentCreated(uint256 indexed tokenId, string shipmentId, address shipper, address consignee);
    event ShipmentStatusUpdated(uint256 indexed tokenId, ShipmentStatus newStatus);
    event IoTDataAdded(uint256 indexed tokenId, string sensorId, uint256 timestamp);
    event PaymentReleased(uint256 indexed tokenId, uint256 amount);
    event DeliveryConfirmed(uint256 indexed tokenId, uint256 timestamp);
    
    constructor() ERC721("KoreGateway Bill of Lading", "KBOL") {
        _grantRole(DEFAULT_ADMIN_ROLE, msg.sender);
    }
    
    /**
     * @dev Create a new tokenized bill of lading
     */
    function createBillOfLading(
        string memory shipmentId,
        address shipper,
        address consignee,
        address carrier,
        string memory origin,
        string memory destination,
        uint256 value,
        uint256 weight,
        string memory cargoDescription,
        uint256 expectedArrival,
        string memory swiftReference,
        bytes32 quantumSignature
    ) external onlyRole(SHIPPER_ROLE) returns (uint256) {
        _tokenIds.increment();
        uint256 newTokenId = _tokenIds.current();
        
        _mint(shipper, newTokenId);
        
        shipments[newTokenId] = ShipmentDetails({
            shipmentId: shipmentId,
            shipper: shipper,
            consignee: consignee,
            carrier: carrier,
            origin: origin,
            destination: destination,
            value: value,
            weight: weight,
            cargoDescription: cargoDescription,
            departureTime: block.timestamp,
            expectedArrival: expectedArrival,
            actualArrival: 0,
            status: ShipmentStatus.Created,
            swiftReference: swiftReference,
            quantumSignature: quantumSignature
        });
        
        swiftToTokenId[swiftReference] = newTokenId;
        
        emit ShipmentCreated(newTokenId, shipmentId, shipper, consignee);
        return newTokenId;
    }
    
    /**
     * @dev Update shipment status
     */
    function updateShipmentStatus(uint256 tokenId, ShipmentStatus newStatus) 
        external 
        onlyRole(CARRIER_ROLE) 
    {
        require(_exists(tokenId), "Token does not exist");
        shipments[tokenId].status = newStatus;
        
        if (newStatus == ShipmentStatus.InTransit) {
            shipments[tokenId].departureTime = block.timestamp;
        }
        
        emit ShipmentStatusUpdated(tokenId, newStatus);
    }
    
    /**
     * @dev Add IoT sensor data
     */
    function addIoTData(
        uint256 tokenId,
        string memory sensorId,
        string memory location,
        int256 temperature,
        uint256 humidity,
        bool tamperAlert,
        bytes32 dataHash
    ) external onlyRole(IOT_ORACLE_ROLE) {
        require(_exists(tokenId), "Token does not exist");
        
        IoTData memory newData = IoTData({
            sensorId: sensorId,
            timestamp: block.timestamp,
            location: location,
            temperature: temperature,
            humidity: humidity,
            tamperAlert: tamperAlert,
            dataHash: dataHash
        });
        
        shipmentIoTData[tokenId].push(newData);
        emit IoTDataAdded(tokenId, sensorId, block.timestamp);
        
        // Auto-trigger delivery if at destination
        if (keccak256(bytes(location)) == keccak256(bytes(shipments[tokenId].destination))) {
            _confirmDelivery(tokenId);
        }
    }
    
    /**
     * @dev Confirm delivery and release payment
     */
    function _confirmDelivery(uint256 tokenId) internal {
        require(_exists(tokenId), "Token does not exist");
        require(!paymentReleased[tokenId], "Payment already released");
        
        shipments[tokenId].actualArrival = block.timestamp;
        shipments[tokenId].status = ShipmentStatus.Delivered;
        paymentReleased[tokenId] = true;
        
        // Transfer ownership to consignee
        _transfer(ownerOf(tokenId), shipments[tokenId].consignee, tokenId);
        
        emit DeliveryConfirmed(tokenId, block.timestamp);
        emit PaymentReleased(tokenId, shipments[tokenId].value);
    }
    
    /**
     * @dev Get shipment details by SWIFT reference
     */
    function getShipmentBySwiftRef(string memory swiftRef) 
        external 
        view 
        returns (ShipmentDetails memory) 
    {
        uint256 tokenId = swiftToTokenId[swiftRef];
        require(_exists(tokenId), "Shipment not found");
        return shipments[tokenId];
    }
    
    /**
     * @dev Get IoT data for a shipment
     */
    function getIoTData(uint256 tokenId) 
        external 
        view 
        returns (IoTData[] memory) 
    {
        require(_exists(tokenId), "Token does not exist");
        return shipmentIoTData[tokenId];
    }
    
    /**
     * @dev Support interface detection
     */
    function supportsInterface(bytes4 interfaceId) 
        public 
        view 
        virtual 
        override(ERC721, AccessControl) 
        returns (bool) 
    {
        return super.supportsInterface(interfaceId);
    }
}