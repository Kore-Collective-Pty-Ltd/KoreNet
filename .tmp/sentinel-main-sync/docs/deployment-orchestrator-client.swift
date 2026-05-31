import Foundation

enum JSONValue: Codable {
    case string(String)
    case number(Double)
    case bool(Bool)
    case object([String: JSONValue])
    case array([JSONValue])
    case null

    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()

        if container.decodeNil() {
            self = .null
        } else if let value = try? container.decode(Bool.self) {
            self = .bool(value)
        } else if let value = try? container.decode(Double.self) {
            self = .number(value)
        } else if let value = try? container.decode(String.self) {
            self = .string(value)
        } else if let value = try? container.decode([String: JSONValue].self) {
            self = .object(value)
        } else if let value = try? container.decode([JSONValue].self) {
            self = .array(value)
        } else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "Unsupported JSON value")
        }
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()

        switch self {
        case .string(let value):
            try container.encode(value)
        case .number(let value):
            try container.encode(value)
        case .bool(let value):
            try container.encode(value)
        case .object(let value):
            try container.encode(value)
        case .array(let value):
            try container.encode(value)
        case .null:
            try container.encodeNil()
        }
    }
}

struct DeploymentOrchestrationRequest: Codable {
    var lickSignature: String
    var continueOnFailure: Bool
    var deployChains: Bool
    var deploySmartContracts: Bool
    var deployBridges: Bool
    var tokens: [TokenDeploymentRequest]
    var coins: [CoinDeploymentRequest]
    var m1Deployments: [M1ContractDeploymentRequest]
}

struct TokenDeploymentRequest: Codable {
    var name: String
    var symbol: String
    var totalSupply: Decimal
    var decimals: Int
    var chains: [String]
    var deployerAddress: String
    var tokenType: String
}

struct CoinDeploymentRequest: Codable {
    var name: String
    var symbol: String
    var totalSupply: Decimal
    var chain: String
    var deployerAddress: String
    var consensusType: String
    var genesisConfig: [String: JSONValue]?
}

struct M1ContractDeploymentRequest: Codable {
    var tokenName: String
    var tokenSymbol: String
    var totalSupply: Decimal
    var decimals: Int
    var deployerAddress: String
    var network: String
    var rpcEndpoint: String
    var lickTimestamp: Int64
}

struct DeploymentPresetPlan: Codable {
    var requestTemplate: DeploymentOrchestrationRequest
    var filesUsed: [String]
    var unresolvedFields: [String]
    var notes: [String]
    var generatedAt: Date
}

struct DeploymentStepResult: Codable {
    var stepName: String
    var success: Bool
    var status: String
    var startedAt: Date
    var completedAt: Date
    var result: JSONValue?
    var errorMessage: String?
}

struct DeploymentOrchestrationResponse: Codable {
    var success: Bool
    var operationId: String
    var status: String
    var startedAt: Date
    var completedAt: Date
    var steps: [DeploymentStepResult]
    var summary: [String: JSONValue]?
    var errorMessage: String?
}

enum DeploymentOrchestratorError: Error {
    case invalidResponse
    case serverError(Int, String)
}

final class DeploymentOrchestratorClient {
    private let baseURL: URL
    private let bearerToken: String
    private let session: URLSession
    private let decoder: JSONDecoder
    private let encoder: JSONEncoder

    init(baseURL: URL, bearerToken: String, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.bearerToken = bearerToken
        self.session = session

        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        self.decoder = decoder

        let encoder = JSONEncoder()
        encoder.dateEncodingStrategy = .iso8601
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
        self.encoder = encoder
    }

    func fetchPresetPlan() async throws -> DeploymentPresetPlan {
        var request = URLRequest(url: baseURL.appending(path: "/api/v1/deployment-orchestrator/preset-plan"))
        request.httpMethod = "GET"
        request.setValue("Bearer \(bearerToken)", forHTTPHeaderField: "Authorization")

        let (data, response) = try await session.data(for: request)
        try validate(response: response, data: data)
        return try decoder.decode(DeploymentPresetPlan.self, from: data)
    }

    func deployAll(request body: DeploymentOrchestrationRequest) async throws -> DeploymentOrchestrationResponse {
        var request = URLRequest(url: baseURL.appending(path: "/api/v1/deployment-orchestrator/deploy-all"))
        request.httpMethod = "POST"
        request.setValue("Bearer \(bearerToken)", forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try encoder.encode(body)

        let (data, response) = try await session.data(for: request)
        try validate(response: response, data: data)
        return try decoder.decode(DeploymentOrchestrationResponse.self, from: data)
    }

    private func validate(response: URLResponse, data: Data) throws {
        guard let http = response as? HTTPURLResponse else {
            throw DeploymentOrchestratorError.invalidResponse
        }

        guard (200..<300).contains(http.statusCode) else {
            let payload = String(data: data, encoding: .utf8) ?? "<empty>"
            throw DeploymentOrchestratorError.serverError(http.statusCode, payload)
        }
    }
}

@main
enum DeploymentOrchestratorExample {
    static func main() async {
        do {
            let client = DeploymentOrchestratorClient(
                baseURL: URL(string: "https://deployment-orchestrator.korenet.cloud")!,
                bearerToken: "<JWT_TOKEN>"
            )

            var preset = try await client.fetchPresetPlan()
            preset.requestTemplate.lickSignature = "<REAL_LICK_SIGNATURE>"

            if !preset.requestTemplate.tokens.isEmpty {
                preset.requestTemplate.tokens[0].deployerAddress = "<TOKEN_DEPLOYER_ADDRESS>"
            }

            if !preset.requestTemplate.coins.isEmpty {
                preset.requestTemplate.coins[0].deployerAddress = "<COIN_DEPLOYER_ADDRESS>"
            }

            if !preset.requestTemplate.m1Deployments.isEmpty {
                preset.requestTemplate.m1Deployments[0].deployerAddress = "<M1_DEPLOYER_ADDRESS>"
                preset.requestTemplate.m1Deployments[0].rpcEndpoint = "<RPC_ENDPOINT>"
            }

            let result = try await client.deployAll(request: preset.requestTemplate)
            print("operation:", result.operationId)
            print("status:", result.status)
        } catch {
            print("orchestrator call failed:", error)
        }
    }
}