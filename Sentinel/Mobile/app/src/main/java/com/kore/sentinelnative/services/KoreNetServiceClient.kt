package com.kore.sentinelnative.services

import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import com.google.gson.Gson
import com.google.gson.JsonObject
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException

/**
 * KoreNet Service Client for integrating with 9 KoreNet backend services:
 * - KoreNation
 * - KorePulse
 * - KoreOrchestrator
 * - Settlement
 * - Compliance
 * - Governance
 * - KoreID
 * - Blockchain
 * - Escrow
 */
class KoreNetServiceClient {
    private val httpClient = OkHttpClient.Builder()
        .addInterceptor(AuthInterceptor())
        .build()
    
    private val gson = Gson()
    
    companion object {
        private const val BASE_URL = "https://api.korenet.cloud"
        private const val KORENATION_URL = "https://korenation.korenet.cloud"
        private const val KOREPULSE_URL = "https://korepulse.korenet.cloud"
        private const val KOREORCHESTRATOR_URL = "https://orchestrator.korenet.cloud"
        private const val SETTLEMENT_URL = "https://settlement.korenet.cloud"
        private const val COMPLIANCE_URL = "https://compliance.korenet.cloud"
        private const val GOVERNANCE_URL = "https://governance.korenet.cloud"
        private const val KOREID_URL = "https://koreid.korenet.cloud"
        private const val BLOCKCHAIN_URL = "https://blockchain.korenet.cloud"
        private const val ESCROW_URL = "https://escrow.korenet.cloud"
    }
    
    private var jwtToken: String? = null
    
    /**
     * Authenticate with KoreID and obtain JWT token
     */
    suspend fun authenticate(email: String, password: String): Result<String> = withContext(Dispatchers.IO) {
        try {
            val json = JsonObject().apply {
                addProperty("email", email)
                addProperty("password", password)
            }
            
            val request = Request.Builder()
                .url("$KOREID_URL/api/auth/login")
                .post(json.toString().toRequestBody("application/json".toMediaType()))
                .build()
            
            val response = httpClient.newCall(request).execute()
            if (response.isSuccessful) {
                val responseBody = response.body?.string() ?: ""
                val jsonResponse = gson.fromJson(responseBody, JsonObject::class.java)
                jwtToken = jsonResponse.get("token")?.asString
                Result.success(jwtToken ?: "")
            } else {
                Result.failure(Exception("Authentication failed: ${response.code}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
    
    /**
     * KoreNation: Get nation/organization information
     */
    suspend fun getNationInfo(nationId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$KORENATION_URL/api/nations/$nationId")
    }
    
    /**
     * KoreNation: List all nations
     */
    suspend fun listNations(): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$KORENATION_URL/api/nations")
    }
    
    /**
     * KorePulse: Get system health status
     */
    suspend fun getSystemHealth(): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$KOREPULSE_URL/api/health")
    }
    
    /**
     * KorePulse: Get service metrics
     */
    suspend fun getServiceMetrics(serviceName: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$KOREPULSE_URL/api/metrics/$serviceName")
    }
    
    /**
     * KoreOrchestrator: Execute workflow
     */
    suspend fun executeWorkflow(workflowId: String, payload: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$KOREORCHESTRATOR_URL/api/workflows/$workflowId/execute", payload.toString())
    }
    
    /**
     * KoreOrchestrator: Get workflow status
     */
    suspend fun getWorkflowStatus(workflowId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$KOREORCHESTRATOR_URL/api/workflows/$workflowId/status")
    }
    
    /**
     * Settlement: Initiate settlement
     */
    suspend fun initiateSettlement(settlementData: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$SETTLEMENT_URL/api/settlements", settlementData.toString())
    }
    
    /**
     * Settlement: Get settlement status
     */
    suspend fun getSettlementStatus(settlementId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$SETTLEMENT_URL/api/settlements/$settlementId")
    }
    
    /**
     * Compliance: Check compliance status
     */
    suspend fun checkCompliance(entityId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$COMPLIANCE_URL/api/compliance/check/$entityId")
    }
    
    /**
     * Compliance: Submit compliance report
     */
    suspend fun submitComplianceReport(reportData: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$COMPLIANCE_URL/api/compliance/reports", reportData.toString())
    }
    
    /**
     * Governance: Get governance rules
     */
    suspend fun getGovernanceRules(): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$GOVERNANCE_URL/api/governance/rules")
    }
    
    /**
     * Governance: Submit governance proposal
     */
    suspend fun submitGovernanceProposal(proposalData: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$GOVERNANCE_URL/api/governance/proposals", proposalData.toString())
    }
    
    /**
     * KoreID: Get user profile
     */
    suspend fun getUserProfile(userId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$KOREID_URL/api/users/$userId")
    }
    
    /**
     * KoreID: Update user profile
     */
    suspend fun updateUserProfile(userId: String, profileData: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPutRequest("$KOREID_URL/api/users/$userId", profileData.toString())
    }
    
    /**
     * Blockchain: Get blockchain status
     */
    suspend fun getBlockchainStatus(): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$BLOCKCHAIN_URL/api/blockchain/status")
    }
    
    /**
     * Blockchain: Submit transaction
     */
    suspend fun submitBlockchainTransaction(txData: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$BLOCKCHAIN_URL/api/blockchain/transactions", txData.toString())
    }
    
    /**
     * Blockchain: Get transaction status
     */
    suspend fun getTransactionStatus(txHash: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$BLOCKCHAIN_URL/api/blockchain/transactions/$txHash")
    }
    
    /**
     * Escrow: Create escrow
     */
    suspend fun createEscrow(escrowData: JsonObject): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$ESCROW_URL/api/escrow", escrowData.toString())
    }
    
    /**
     * Escrow: Release escrow
     */
    suspend fun releaseEscrow(escrowId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedPostRequest("$ESCROW_URL/api/escrow/$escrowId/release", "{}")
    }
    
    /**
     * Escrow: Get escrow status
     */
    suspend fun getEscrowStatus(escrowId: String): Result<String> = withContext(Dispatchers.IO) {
        makeAuthenticatedRequest("$ESCROW_URL/api/escrow/$escrowId")
    }
    
    private fun makeAuthenticatedRequest(url: String): Result<String> {
        return try {
            val request = Request.Builder()
                .url(url)
                .get()
                .build()
            
            val response = httpClient.newCall(request).execute()
            if (response.isSuccessful) {
                Result.success(response.body?.string() ?: "")
            } else {
                Result.failure(Exception("Request failed: ${response.code} - ${response.message}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
    
    private fun makeAuthenticatedPostRequest(url: String, body: String): Result<String> {
        return try {
            val request = Request.Builder()
                .url(url)
                .post(body.toRequestBody("application/json".toMediaType()))
                .build()
            
            val response = httpClient.newCall(request).execute()
            if (response.isSuccessful) {
                Result.success(response.body?.string() ?: "")
            } else {
                Result.failure(Exception("Request failed: ${response.code} - ${response.message}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
    
    private fun makeAuthenticatedPutRequest(url: String, body: String): Result<String> {
        return try {
            val request = Request.Builder()
                .url(url)
                .put(body.toRequestBody("application/json".toMediaType()))
                .build()
            
            val response = httpClient.newCall(request).execute()
            if (response.isSuccessful) {
                Result.success(response.body?.string() ?: "")
            } else {
                Result.failure(Exception("Request failed: ${response.code} - ${response.message}"))
            }
        } catch (e: Exception) {
            Result.failure(e)
        }
    }
    
    /**
     * Auth interceptor to add JWT token to requests
     */
    private inner class AuthInterceptor : Interceptor {
        override fun intercept(chain: Interceptor.Chain): Response {
            val originalRequest = chain.request()
            val requestBuilder = originalRequest.newBuilder()
            
            jwtToken?.let {
                requestBuilder.addHeader("Authorization", "Bearer $it")
            }
            
            return chain.proceed(requestBuilder.build())
        }
    }
}
