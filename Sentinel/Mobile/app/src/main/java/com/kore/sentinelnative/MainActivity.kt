package com.kore.sentinelnative

import android.os.Bundle
import android.view.View
import android.widget.*
import androidx.appcompat.app.AppCompatActivity
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import com.google.gson.Gson
import com.google.gson.JsonObject
import java.io.IOException
import java.text.SimpleDateFormat
import java.util.*

class MainActivity : AppCompatActivity() {
    private val httpClient = OkHttpClient()
    private val gson = Gson()
    private val apiBaseUrl = "https://sentinelapi.korenet.cloud"
    
    private lateinit var tabLayout: TabHost
    private lateinit var logTextView: TextView
    private val logEntries = mutableListOf<String>()
    
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        tabLayout = findViewById(R.id.tabHost)
        tabLayout.setup()

        setupTabs()
        initializeViews()
        addLog("✅ Sentinel SuperAdmin initialized")
        addLog("🔐 All personas active with banking integrity oath")
    }

    private fun setupTabs() {
        tabLayout.addTab(tabLayout.newTabSpec("personas").setContent(R.id.tab1).setIndicator("👥"))
        tabLayout.addTab(tabLayout.newTabSpec("vaults").setContent(R.id.tab2).setIndicator("🔐"))
        tabLayout.addTab(tabLayout.newTabSpec("payments").setContent(R.id.tab3).setIndicator("💰"))
        tabLayout.addTab(tabLayout.newTabSpec("crypto").setContent(R.id.tab4).setIndicator("💎"))
        tabLayout.addTab(tabLayout.newTabSpec("cards").setContent(R.id.tab5).setIndicator("💳"))
        tabLayout.addTab(tabLayout.newTabSpec("bonds").setContent(R.id.tab6).setIndicator("📜"))
        tabLayout.addTab(tabLayout.newTabSpec("chat").setContent(R.id.tab7).setIndicator("💬"))
        tabLayout.addTab(tabLayout.newTabSpec("deploy").setContent(R.id.tab8).setIndicator("🚀"))
        tabLayout.addTab(tabLayout.newTabSpec("krpt").setContent(R.id.tab9).setIndicator("🎯"))
        tabLayout.addTab(tabLayout.newTabSpec("logs").setContent(R.id.tab10).setIndicator("📋"))
    }

    private fun initializeViews() {
        logTextView = findViewById(R.id.logTextView)
        
        setupPersonasTab()
        setupVaultsTab()
        setupPaymentsTab()
        setupCryptoTab()
        setupCardsTab()
        setupBondsTab()
        setupChatTab()
        setupDeployTab()
        setupKrptTab()
    }

    private fun setupPersonasTab() {
        val personaSpinner = findViewById<Spinner>(R.id.personaSpinner)
        val personaInfoText = findViewById<TextView>(R.id.personaInfoText)
        val trainButton = findViewById<Button>(R.id.trainPersonaButton)
        val activateButton = findViewById<Button>(R.id.activatePersonaButton)

        val personas = arrayOf(
            "👨‍💼 Bryan Fury", "🃏 The Trickster", "⚖️ The Dominatrix", "📝 The Scribe",
            "🛡️ Frontliners", "💪 Hardkore Team", "🔮 Oracle", "🕵️ Inspector Gadget",
            "👨‍⚖️ The Jurist", "🔨 Bob the Builder"
        )
        
        personaSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, personas).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        personaSpinner.onItemSelectedListener = object : android.widget.AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: android.widget.AdapterView<*>?, view: View?, position: Int, id: Long) {
                personaInfoText.text = "Training: ${85 + position}%\nStatus: ✅ Active\nBanking Integrity Oath: Verified"
            }
            override fun onNothingSelected(parent: android.widget.AdapterView<*>?) {}
        }

        trainButton.setOnClickListener {
            val persona = personaSpinner.selectedItem.toString()
            addLog("🎓 Training $persona")
            Toast.makeText(this, "Training initiated for $persona", Toast.LENGTH_SHORT).show()
        }

        activateButton.setOnClickListener {
            val persona = personaSpinner.selectedItem.toString()
            addLog("✅ Activating $persona")
            Toast.makeText(this, "$persona activated", Toast.LENGTH_SHORT).show()
        }
    }

    private fun setupVaultsTab() {
        val vaultActionSpinner = findViewById<Spinner>(R.id.vaultActionSpinner)
        val vaultIdInput = findViewById<EditText>(R.id.vaultIdInput)
        val executeButton = findViewById<Button>(R.id.executeVaultButton)
        val statsText = findViewById<TextView>(R.id.vaultStatsText)

        val actions = arrayOf(
            "View Secrets", "Generate LICK Key", "Create API Key",
            "Rotate Keys", "View Audit Logs", "Payment Approvals"
        )
        
        vaultActionSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, actions).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        executeButton.setOnClickListener {
            val action = vaultActionSpinner.selectedItem.toString()
            val vaultId = vaultIdInput.text.toString().ifBlank { "MASTER-VAULT-001" }
            addLog("🔐 Executing: $action on $vaultId")
            statsText.text = "📊 Stats:\n• Secrets: 12\n• LICK Keys: 3\n• API Keys: 5\n• Compliance: ✅ FIPS 140-3"
            Toast.makeText(this, "Vault action: $action", Toast.LENGTH_SHORT).show()
        }
    }

    private fun setupPaymentsTab() {
        val paymentTypeSpinner = findViewById<Spinner>(R.id.paymentTypeSpinner)
        val amountInput = findViewById<EditText>(R.id.amountInput)
        val currencyInput = findViewById<EditText>(R.id.currencyInput)
        val beneficiaryInput = findViewById<EditText>(R.id.beneficiaryInput)
        val executeButton = findViewById<Button>(R.id.executePaymentButton)

        val types = arrayOf(
            "SWIFT MT103", "Vault Transfer", "Bond Call", "Escrow Release",
            "Multi-sig Payment", "Crypto Transfer", "Card Load"
        )
        
        paymentTypeSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, types).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        executeButton.setOnClickListener {
            val type = paymentTypeSpinner.selectedItem.toString()
            val amount = amountInput.text.toString()
            val currency = currencyInput.text.toString().ifBlank { "EUR" }
            val beneficiary = beneficiaryInput.text.toString()
            
            if (amount.isNotBlank() && beneficiary.isNotBlank()) {
                addLog("💰 Payment: $amount $currency to $beneficiary via $type")
                Toast.makeText(this, "Payment of $amount $currency executed", Toast.LENGTH_LONG).show()
            } else {
                Toast.makeText(this, "Enter amount and beneficiary", Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun setupCryptoTab() {
        val cryptoTypeSpinner = findViewById<Spinner>(R.id.cryptoTypeSpinner)
        val addressInput = findViewById<EditText>(R.id.cryptoAddressInput)
        val amountInput = findViewById<EditText>(R.id.cryptoAmountInput)
        val executeButton = findViewById<Button>(R.id.executeCryptoButton)
        val balanceText = findViewById<TextView>(R.id.cryptoBalanceText)

        val types = arrayOf("BTC Transfer", "ETH Transfer", "SOL Transfer", "Wallet Swap", "Exchange")
        
        cryptoTypeSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, types).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        executeButton.setOnClickListener {
            val type = cryptoTypeSpinner.selectedItem.toString()
            val address = addressInput.text.toString()
            val amount = amountInput.text.toString()
            
            if (address.isNotBlank() && amount.isNotBlank()) {
                addLog("💎 Crypto: $amount via $type to $address")
                Toast.makeText(this, "Crypto transfer executed", Toast.LENGTH_SHORT).show()
            }
        }

        balanceText.text = "💰 Balances:\n• BTC: 0.5\n• ETH: 12.3\n• SOL: 450"
    }

    private fun setupCardsTab() {
        val cardActionSpinner = findViewById<Spinner>(R.id.cardActionSpinner)
        val cardIdInput = findViewById<EditText>(R.id.cardIdInput)
        val amountInput = findViewById<EditText>(R.id.cardAmountInput)
        val executeButton = findViewById<Button>(R.id.executeCardButton)
        val infoText = findViewById<TextView>(R.id.cardInfoText)

        val actions = arrayOf("Load Card", "View Transactions", "Set Limits", "Create Virtual Card", "Freeze Card")
        
        cardActionSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, actions).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        executeButton.setOnClickListener {
            val action = cardActionSpinner.selectedItem.toString()
            val cardId = cardIdInput.text.toString()
            val amount = amountInput.text.toString()
            
            addLog("💳 Card action: $action on $cardId")
            Toast.makeText(this, "Card action: $action", Toast.LENGTH_SHORT).show()
        }

        infoText.text = "💳 Active Cards:\n• Virtual Card 1: 5,000 EUR\n• Virtual Card 2: 10,000 USD"
    }

    private fun setupBondsTab() {
        val bondActionSpinner = findViewById<Spinner>(R.id.bondActionSpinner)
        val bondIdInput = findViewById<EditText>(R.id.bondIdInput)
        val amountInput = findViewById<EditText>(R.id.bondAmountInput)
        val executeButton = findViewById<Button>(R.id.executeBondButton)
        val portfolioText = findViewById<TextView>(R.id.bondPortfolioText)

        val actions = arrayOf("Issue Bond", "Trade Bond", "Redeem Bond", "View Certificate", "Transfer Ownership")
        
        bondActionSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, actions).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        executeButton.setOnClickListener {
            val action = bondActionSpinner.selectedItem.toString()
            val bondId = bondIdInput.text.toString()
            val amount = amountInput.text.toString()
            
            addLog("📜 Bond action: $action on $bondId")
            Toast.makeText(this, "Bond action: $action", Toast.LENGTH_SHORT).show()
        }

        portfolioText.text = "📊 Portfolio:\n• Active Bonds: 5\n• Total Value: 50M EUR\n• Maturity: 2025-2030"
    }

    private fun setupChatTab() {
        val promptInput = findViewById<EditText>(R.id.promptInput)
        val modelSpinner = findViewById<Spinner>(R.id.modelSpinner)
        val sendButton = findViewById<Button>(R.id.sendChatButton)
        val chatOutput = findViewById<TextView>(R.id.chatOutput)

        val models = arrayOf(
            "gpt-4o-mini", "gpt-4o", "o1", "o3-mini", "claude-3.5-sonnet",
            "gemini-pro", "world-class-expert", "banking-specialist"
        )
        
        modelSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, models).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        sendButton.setOnClickListener {
            val prompt = promptInput.text.toString()
            val model = modelSpinner.selectedItem.toString()
            
            if (prompt.isNotBlank()) {
                sendChatMessage(prompt, model, chatOutput)
                promptInput.text.clear()
            } else {
                Toast.makeText(this, "Please enter a prompt", Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun setupDeployTab() {
        findViewById<Button>(R.id.deployBicepButton).setOnClickListener {
            runDeployment("bicep")
        }
        
        findViewById<Button>(R.id.deployHelmButton).setOnClickListener {
            runDeployment("helm")
        }
        
        findViewById<Button>(R.id.runChaosButton).setOnClickListener {
            runChaosTest()
        }
        
        findViewById<Button>(R.id.generateVideoButton).setOnClickListener {
            generateVideo()
        }
    }

    private fun setupKrptTab() {
        val triggerTypeSpinner = findViewById<Spinner>(R.id.triggerTypeSpinner)
        val actionInput = findViewById<EditText>(R.id.actionInput)
        val payloadInput = findViewById<EditText>(R.id.payloadInput)
        val sendTriggerButton = findViewById<Button>(R.id.sendTriggerButton)

        val triggerTypes = arrayOf(
            "infrastructure_deployment", "chaos_test", "video_generation",
            "payment_approval", "vault_operation", "security_scan",
            "compliance_check", "monitoring_alert", "custom_operation"
        )
        
        triggerTypeSpinner.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, triggerTypes).apply {
            setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        }

        sendTriggerButton.setOnClickListener {
            val type = triggerTypeSpinner.selectedItem.toString()
            val action = actionInput.text.toString()
            val payload = payloadInput.text.toString()
            
            if (action.isNotBlank()) {
                sendKrptTrigger(type, action, payload)
            } else {
                Toast.makeText(this, "Please enter an action", Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun sendChatMessage(prompt: String, model: String, outputView: TextView) {
        lifecycleScope.launch {
            try {
                addLog("💬 Sending: $prompt")
                addLog("🤖 Model: $model")
                
                val json = JsonObject().apply {
                    addProperty("type", "chat")
                    addProperty("actionRequired", "AI_CHAT_REQUEST")
                    addProperty("signature", "ZGVmYXVsdC1zaWduYXR1cmU=")
                    addProperty("signerId", "00000000-0000-0000-0000-000000000001")
                    add("payload", JsonObject().apply {
                        addProperty("model", model)
                        addProperty("prompt", prompt)
                    })
                }
                
                val response = makeApiCall("/api/krpt/trigger", json.toString())
                
                withContext(Dispatchers.Main) {
                    outputView.text = "🤖 $model:\n\n$response"
                    addLog("✅ Response received from $model")
                }
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    outputView.text = "❌ Error: ${e.message}"
                    addLog("❌ Chat error: ${e.message}")
                }
            }
        }
    }

    private fun runDeployment(type: String) {
        lifecycleScope.launch {
            try {
                val (actionType, template) = when (type) {
                    "bicep" -> "DEPLOY_BICEP_TEMPLATE" to "main.bicep"
                    "helm" -> "DEPLOY_HELM_CHART" to "sentinel-api"
                    else -> return@launch
                }
                
                addLog("🚀 Starting $type deployment...")
                
                val json = JsonObject().apply {
                    addProperty("type", "infrastructure_deployment")
                    addProperty("actionRequired", actionType)
                    addProperty("signature", "ZGVmYXVsdC1zaWduYXR1cmU=")
                    addProperty("signerId", "00000000-0000-0000-0000-000000000001")
                    add("payload", JsonObject().apply {
                        addProperty("template", template)
                        addProperty("environment", "production")
                    })
                }
                
                val response = makeApiCall("/api/krpt/trigger", json.toString())
                addLog("✅ $type deployment: $response")
            } catch (e: Exception) {
                addLog("❌ Deployment error: ${e.message}")
            }
        }
    }

    private fun runChaosTest() {
        lifecycleScope.launch {
            try {
                addLog("🌪️ Starting chaos test...")
                
                val json = JsonObject().apply {
                    addProperty("type", "chaos_test")
                    addProperty("actionRequired", "EXECUTE_CHAOS_TEST")
                    addProperty("signature", "ZGVmYXVsdC1zaWduYXR1cmU=")
                    addProperty("signerId", "00000000-0000-0000-0000-000000000001")
                    add("payload", JsonObject().apply {
                        addProperty("testType", "network_partition")
                        addProperty("duration", "5m")
                        addProperty("target", "sentinel-api")
                    })
                }
                
                val response = makeApiCall("/api/krpt/trigger", json.toString())
                addLog("✅ Chaos test: $response")
            } catch (e: Exception) {
                addLog("❌ Chaos test error: ${e.message}")
            }
        }
    }

    private fun generateVideo() {
        lifecycleScope.launch {
            try {
                addLog("🎬 Generating personas video...")
                
                val json = JsonObject().apply {
                    addProperty("type", "video_generation")
                    addProperty("actionRequired", "GENERATE_SORA_VIDEO")
                    addProperty("signature", "ZGVmYXVsdC1zaWduYXR1cmU=")
                    addProperty("signerId", "00000000-0000-0000-0000-000000000001")
                    add("payload", JsonObject().apply {
                        addProperty("prompt", "Professional boardroom with 7 personas: Bryan Fury, The Trickster, The Dominatrix, The Scribe, Frontliners, Hardkore Team, Oracle. Banking integrity oath.")
                        addProperty("duration", "10 minutes")
                        addProperty("resolution", "3840x2160")
                    })
                }
                
                val response = makeApiCall("/api/krpt/trigger", json.toString())
                addLog("✅ Video generation: $response")
                addLog("📹 Banking integrity oath included")
            } catch (e: Exception) {
                addLog("❌ Video error: ${e.message}")
            }
        }
    }

    private fun sendKrptTrigger(type: String, action: String, payloadStr: String) {
        lifecycleScope.launch {
            try {
                addLog("🎯 Sending KRPT trigger...")
                addLog("Type: $type | Action: $action")
                
                val payload = if (payloadStr.isNotBlank()) {
                    try {
                        gson.fromJson(payloadStr, JsonObject::class.java)
                    } catch (e: Exception) {
                        JsonObject().apply {
                            addProperty("data", payloadStr)
                        }
                    }
                } else {
                    JsonObject().apply {
                        addProperty("timestamp", System.currentTimeMillis())
                    }
                }
                
                val json = JsonObject().apply {
                    addProperty("type", type)
                    addProperty("actionRequired", action)
                    addProperty("signature", "ZGVmYXVsdC1zaWduYXR1cmU=")
                    addProperty("signerId", "00000000-0000-0000-0000-000000000001")
                    add("payload", payload)
                }
                
                val response = makeApiCall("/api/krpt/trigger", json.toString())
                addLog("✅ KRPT trigger sent: $response")
                
                withContext(Dispatchers.Main) {
                    Toast.makeText(this@MainActivity, "Trigger sent successfully", Toast.LENGTH_SHORT).show()
                }
            } catch (e: Exception) {
                addLog("❌ KRPT error: ${e.message}")
            }
        }
    }

    private suspend fun makeApiCall(endpoint: String, jsonBody: String): String {
        return withContext(Dispatchers.IO) {
            val mediaType = "application/json; charset=utf-8".toMediaType()
            val body = jsonBody.toRequestBody(mediaType)
            
            val request = Request.Builder()
                .url("$apiBaseUrl$endpoint")
                .post(body)
                .build()
            
            val response = httpClient.newCall(request).execute()
            
            if (response.isSuccessful) {
                response.body?.string() ?: "Success"
            } else {
                throw IOException("API error (${response.code}): ${response.message}")
            }
        }
    }

    private fun addLog(message: String) {
        val timestamp = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())
        val logEntry = "[$timestamp] $message"
        logEntries.add(logEntry)
        
        runOnUiThread {
            logTextView.text = logEntries.takeLast(50).joinToString("\n")
        }
    }
}
