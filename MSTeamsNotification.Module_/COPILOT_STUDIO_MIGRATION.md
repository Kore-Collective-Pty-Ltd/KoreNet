# Migrating KoreNet Agents to Microsoft Copilot Studio

## Overview

This guide shows how to migrate your 16 KoreNet agent personas from the current Bot Framework implementation to **Microsoft Copilot Studio**, which provides:

✅ **Built-in conversation memory** - No custom state management needed  
✅ **Natural multi-turn dialogues** - Context preserved automatically  
✅ **Low-code deployment** - Visual designer for agent configuration  
✅ **Enterprise-grade** - Native Teams integration, security, compliance  
✅ **Agent orchestration** - Multi-agent workflows built-in  

## Architecture Comparison

### Current Architecture (Bot Framework)
```
Teams → Bot Connector → KoreNetTeamsBot → PersonaRouter → ConversationalAIService → Azure OpenAI
                                                ↓
                                    ConversationMemoryService (custom)
```

### Copilot Studio Architecture
```
Teams → Copilot Studio Agent → Custom Actions (APIs) → Azure OpenAI
         ↓
    Built-in Conversation Memory + Context Management
```

## Migration Steps

### Step 1: Create Copilot Studio Workspace

1. Navigate to https://copilotstudio.microsoft.com
2. Sign in with your Azure AD account
3. Create a new **Agent** (one per persona)
4. Choose **Teams** as the primary channel

### Step 2: Configure Agent Personas

For each of the 16 personas, create a separate agent:

#### Example: Benjii Agent Configuration

**Agent Name:** Benjii  
**Description:** Strategic AI Orchestrator & Quantum Financial Architect  

**Instructions (System Prompt):**
```
You are Benjii, the Strategic AI Orchestrator & Quantum Financial Architect for KoreNet v8.0.0.

Your expertise areas:
- Strategic AI orchestration plans
- Q.U.E.S.T. system operations
- Quantum-secured financial infrastructure deployment
- Multi-agent AI operations coordination

You have COMPLETE MEMORY of this conversation. Remember all previous messages and build on the context naturally.

KoreNet Context:
- Enterprise financial technology platform
- Handles payments, settlements, compliance, security
- Multi-agent AI orchestration with 16 specialized agents
- DLT integration, universal ledgers (ULL, UBL, UAL)
- LICK authentication, Sentinel security

Respond professionally and demonstrate deep expertise. Reference previous messages when relevant.
```

**Knowledge Sources:**
- Upload KoreNet documentation
- Connect to your KoreNet API (see Step 3)

### Step 3: Create Custom Actions (API Integration)

Copilot Studio agents can call your existing KoreNet APIs via Custom Actions:

#### 3a. Create OpenAPI Spec for KoreNet Operations

```yaml
openapi: 3.0.0
info:
  title: KoreNet Agent Actions API
  version: 1.0.0
servers:
  - url: https://api.korenet.cloud/api/v1
paths:
  /payment/trace:
    post:
      operationId: tracePayment
      summary: Trace a payment by transaction ID
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                transactionId:
                  type: string
      responses:
        '200':
          description: Payment trace results
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                  trace:
                    type: object
  
  /cases/create:
    post:
      operationId: createCase
      summary: Create a support case
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                title:
                  type: string
                description:
                  type: string
                severity:
                  type: string
      responses:
        '200':
          description: Case created
          content:
            application/json:
              schema:
                type: object
                properties:
                  caseId:
                    type: string
                  status:
                    type: string

  /infrastructure/scale:
    post:
      operationId: scaleInfrastructure
      summary: Scale infrastructure resources (King Kong)
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                resourceType:
                  type: string
                targetCapacity:
                  type: integer
      responses:
        '200':
          description: Scaling initiated
```

#### 3b. Import into Copilot Studio

1. In Copilot Studio, go to **Actions** → **+ Add an action**
2. Choose **From OpenAPI**
3. Upload your OpenAPI spec
4. Configure authentication (API Key, OAuth, Managed Identity)
5. Test the actions

### Step 4: Configure Conversation Memory Settings

In Copilot Studio, conversation memory is automatic, but you can customize:

**Memory Settings:**
- **Conversation retention:** 24 hours (configurable)
- **Context window:** Last 50 messages (auto-managed)
- **Variable persistence:** Session-scoped

**Custom Memory Variables (Optional):**
```yaml
Variables:
  - Name: active_case_id
    Type: String
    Scope: Conversation
  
  - Name: user_preferences
    Type: Object
    Scope: User
  
  - Name: transaction_context
    Type: Array
    Scope: Conversation
```

### Step 5: Deploy to Teams

#### Per-Agent Deployment

1. In Copilot Studio, go to **Channels** → **Microsoft Teams**
2. Click **Open bot** → **Add to Teams**
3. Install in your KoreNet Teams workspace
4. Configure per App ID:
   - Benjii: `7178fbe6-a8a9-4637-b28b-89f55ee03307`
   - Admiral Togo: `ff90c742-8d2b-42bf-930a-c07b18136ffd`
   - Captain Benton: `7fe6e5bd-446a-489b-ad75-c446ddbdba99`
   - (etc. for all 16 agents)

#### Unified Deployment (Agent Routing)

Alternatively, create ONE master agent with routing logic:

```yaml
Topic: Route to Persona
Trigger: User sends message
Conditions:
  - Bot App ID = "7178fbe6-a8a9-4637-b28b-89f55ee03307"
    → Set Variable: AgentPersona = "Benjii"
  - Bot App ID = "ff90c742-8d2b-42bf-930a-c07b18136ffd"
    → Set Variable: AgentPersona = "Admiral Togo"
  # ... etc

Actions:
  - Call Generative AI with persona-specific prompt
  - Return response
```

### Step 6: Migrate Azure OpenAI Integration

Copilot Studio natively integrates with Azure OpenAI:

**Configuration:**
1. Go to **Settings** → **AI capabilities**
2. Choose **Azure OpenAI Service**
3. Enter your endpoint and deployment:
   - Endpoint: `https://[your-openai].openai.azure.com/`
   - Deployment: `gpt-5.4`
   - API Key: (from Azure portal)

**Or use Generative Actions:**
```
Node: Call Generative AI
Properties:
  - Model: gpt-5.4
  - System Prompt: [From persona configuration]
  - Context: {Conversation.History}
  - Max Tokens: 1000
  - Temperature: 0.7
```

### Step 7: Testing Full Memory

Test conversation continuity:

**Test Script:**
```
User: "Hi Benjii, I need to deploy a quantum-secured payment gateway"
Benjii: "Understood. Let me help you deploy a quantum-secured payment gateway..."

User: "What encryption should we use?"
Benjii: "For the quantum-secured payment gateway we're deploying, I recommend..."

User: "How long will deployment take?"
Benjii: "The quantum-secured gateway deployment we discussed typically takes..."
```

Notice how the agent references previous context automatically.

## Conversation Memory Features

### What You Get Automatically

✅ **Multi-turn context** - Agents remember entire conversation  
✅ **Entity tracking** - Automatically extracts and remembers entities  
✅ **Topic switching** - Handles context switches gracefully  
✅ **Clarification** - Asks for context when needed  
✅ **Personalization** - Learns user preferences over time  

### Advanced Memory Patterns

**User Profile Memory:**
```yaml
On: Conversation Start
Actions:
  - Retrieve user profile from {User.Id}
  - Set conversation variable: user_preferences
  - Greet with personalization
```

**Cross-Conversation Memory:**
```yaml
On: Important Decision Made
Actions:
  - Store decision in Dataverse
  - Tag with {User.Id} and {Conversation.Id}
  - Reference in future conversations
```

## Migration Timeline

| Week | Activity | Outcome |
|------|----------|---------|
| 1 | Create 3 pilot agents (Benjii, Sentinel, King Kong) | Validate architecture |
| 2 | Configure custom actions & API integration | Test KoreNet API calls |
| 3 | Deploy remaining 13 agents | Full agent coverage |
| 4 | User acceptance testing | Validate memory & UX |
| 5 | Production rollout | Replace Bot Framework |

## Cost Comparison

### Current Bot Framework Approach
- Azure Bot Service: ~$0.50/1k messages
- Azure OpenAI: ~$0.03/1k tokens (input) + $0.06/1k tokens (output)
- Storage (Cosmos/Blob): ~$25/month
- **Total:** ~$75-150/month (depends on usage)

### Copilot Studio Approach
- Copilot Studio: $200/agent/month (includes 10k messages)
- OR Copilot Studio Pay-as-you-go: $0.50/conversation
- Azure OpenAI: Same as above
- **Total:** $200-3200/month for 16 agents (OR pay-per-use)

**Recommendation:** Start with 3-5 high-value agents, expand based on adoption

## Fallback: Hybrid Approach

Keep Bot Framework but enhance with Copilot Studio orchestration:

```
Teams User Message
    ↓
Copilot Studio (Router + Memory)
    ↓
Call your existing KoreNetTeamsBot as Custom Action
    ↓
Return enriched response with full context
```

This gives you Copilot Studio's memory management while leveraging existing code.

## Next Steps

1. **POC:** Create Benjii agent in Copilot Studio (1 day)
2. **Test:** Validate conversation memory works as expected
3. **Decide:** Full migration vs hybrid approach
4. **Scale:** Roll out remaining agents

## Support Resources

- [Copilot Studio Documentation](https://learn.microsoft.com/microsoft-copilot-studio/)
- [Azure OpenAI Integration](https://learn.microsoft.com/microsoft-copilot-studio/nlu-generative-answers-azure-openai)
- [Custom Actions Guide](https://learn.microsoft.com/microsoft-copilot-studio/advanced-plugin-actions)
- [Teams Integration](https://learn.microsoft.com/microsoft-copilot-studio/publication-add-bot-to-microsoft-teams)

---

**Ready to start?** The quickest path is creating one agent in Copilot Studio to validate the approach before full migration.
