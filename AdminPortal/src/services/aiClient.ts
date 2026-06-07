
interface AIMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp?: Date;
}

interface AIRequest {
  model: string;
  messages: AIMessage[];
  context: {
    pageContext: string;
    user: {
      username: string;
      role: string;
      koreId?: string;
    };
    dashboards: string[];
    services: string[];
  };
  tools?: string[];
  stream?: boolean;
}

interface AIResponse {
  response: string;
  model: string;
  toolCalls?: Array<{
    tool: string;
    parameters: Record<string, unknown>;
    result: unknown;
  }>;
  reasoning?: string;
}

const VALID_RESPONSE_ITEM_ID = /^rs[_-]/i;

export const sanitizeInputItems = (items: unknown): unknown => {
  if (!Array.isArray(items)) {
    return items;
  }

  return items.map((item) => {
    if (!item || typeof item !== 'object') {
      return item;
    }

    const inputItem = { ...(item as Record<string, unknown>) };
    const rawId = inputItem.id;

    if (typeof rawId === 'string') {
      const normalizedId = rawId.trim();
      if (!VALID_RESPONSE_ITEM_ID.test(normalizedId)) {
        delete inputItem.id;
      } else {
        inputItem.id = normalizedId;
      }
    }

    return inputItem;
  });
};

export const sanitizeRequestPayload = (request: AIRequest, stream = false): Record<string, unknown> => {
  const payload = {
    ...request,
    messages: Array.isArray(request.messages)
      ? request.messages.map(({ role, content }) => ({ role, content }))
      : [],
    tools: request.tools || [
      'kore-oracle',      // Price feeds and data services
      'kore-router',      // Optimal payment routing with AI/ML
      'kore-escrow',      // Smart contract escrow
      'kore-ledger',      // Ledger search and posting
      'kore-settlement',  // Settlement operations
      'kore-treasury',    // Treasury management with ML forecasting
      'stripe-webhook',   // Stripe integration
      'wise-webhook',     // Wise integration
      'kore-chain',       // Blockchain operations
      'kore-vault',       // Vault operations
      'kore-now',         // Real-time processing
      'kore-orchestrator', // Cross-service orchestration
      'approvals',        // Approval workflows
      'krpt',             // KRPT token operations
      'sentinel',         // Security monitoring
      'benjii',           // Benjii command center
      'koredex',          // Decentralized exchange
      'koreup',           // KoreUp operations
      'koreexchange',     // Exchange operations
      'foundry',          // NVIDIA Foundry Toolkit integration
      'koreid',           // KoreID identity management
      'korepulse',        // KorePulse health monitoring
      'korevalues',       // KoreValues valuation
      'korecard',         // KoreCard operations
      'treasury-ml',      // Treasury ML predictions
      'ops-ai-triage',    // Ops AI triage and remediation
      'korerouter-ai',    // KoreRouter AI suggestions
      'nvidia-nim',       // NVIDIA NIM inference
      'persona-engine'    // Persona-aware UI engine
    ],
    features: {
      symbolic: true,           // Symbolic AI reasoning
      orchestration: true,      // Multi-service orchestration
      security: 'military',     // Military-grade security
      integration: 'omniversal', // Full cross-integration
      realtime: true,           // Real-time updates
      audit: true               // Full audit trail
    }
  } as Record<string, unknown>;

  const inputItems = sanitizeInputItems(payload.input);
  if (inputItems !== undefined) {
    payload.input = inputItems;
  }

  if (stream) {
    payload.stream = true;
  }

  return payload;
};

class AIClient {
  private baseUrl: string;
  private token: string | null = null;

  constructor() {
    this.baseUrl = (import.meta as any).env?.VITE_AI_ASSISTANT_URL || 'https://api.korenet.cloud/api';
  }

  setToken(token: string) {
    this.token = token;
  }

  async sendMessage(request: AIRequest): Promise<AIResponse> {
    try {
      const response = await fetch(`${this.baseUrl}/ai/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(this.token && { 'Authorization': `Bearer ${this.token}` })
        },
        body: JSON.stringify(sanitizeRequestPayload(request))
      });

      if (!response.ok) {
        throw new Error(`AI Gateway error: ${response.status}`);
      }

      return await response.json();
    } catch (error) {
      console.error('AI Client error:', error);
      return {
        response: 'I apologize, but I\'m currently unable to connect to the AI gateway. The admin portal navigation and dashboards remain fully functional.',
        model: request.model
      };
    }
  }

  async *streamMessage(request: AIRequest): AsyncGenerator<string, void, unknown> {
    try {
      const response = await fetch(`${this.baseUrl}/ai/stream`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(this.token && { 'Authorization': `Bearer ${this.token}` })
        },
        body: JSON.stringify(sanitizeRequestPayload(request, true))
      });

      if (!response.ok) {
        throw new Error(`AI Gateway error: ${response.status}`);
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error('Stream not available');
      }

      const decoder = new TextDecoder();
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        
        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');
        
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const data = line.slice(6);
            if (data === '[DONE]') return;
            try {
              const parsed = JSON.parse(data);
              if (parsed.content) {
                yield parsed.content;
              }
            } catch (e) {
            }
          }
        }
      }
    } catch (error) {
      console.error('AI Stream error:', error);
      yield 'I apologize, but I\'m currently unable to connect to the AI gateway. The admin portal navigation and dashboards remain fully functional.';
    }
  }

  async getAvailableTools(): Promise<Array<{ name: string; description: string; }>> {
    try {
      const response = await fetch(`${this.baseUrl}/ai/tools`, {
        headers: {
          ...(this.token && { 'Authorization': `Bearer ${this.token}` })
        }
      });

      if (!response.ok) {
        throw new Error(`AI Gateway error: ${response.status}`);
      }

      return await response.json();
    } catch (error) {
      console.error('Failed to fetch tools:', error);
      return [];
    }
  }
}

export const aiClient = new AIClient();
export type { AIMessage, AIRequest, AIResponse };
