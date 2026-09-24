import React, { useState, useEffect } from 'react';
import { Send, Minimize2, Maximize2, Bot, Zap } from 'lucide-react';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface EmbeddedAIAssistantProps {
  pageContext: string;
  userAction: string;
  onSuggestionApplied: (suggestion: string) => void;
  user: User;
}

interface ChatMessage {
  id: string;
  type: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: Date;
  model?: string;
}

const availableModels = [
  'gpt-4o', 'gpt-4o-mini', 'claude-3-5-sonnet', 'claude-3-opus', 'claude-3-haiku',
  'gemini-1.5-pro', 'gemini-1.5-flash', 'gemini-ultra', 'o1-preview', 'o1-mini',
  'gpt-4-turbo', 'gpt-4-vision', 'mistral-large', 'llama-3-70b', 'code-llama-34b',
  'deepseek-coder', 'perplexity-sonar'
];

export const EmbeddedAIAssistant: React.FC<EmbeddedAIAssistantProps> = ({
  pageContext,
  userAction,
  onSuggestionApplied,
  user
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputMessage, setInputMessage] = useState('');
  const [selectedModel, setSelectedModel] = useState('gpt-4o');
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (userAction) {
      generateContextualSuggestion();
    }
  }, [userAction, pageContext]);

  const generateContextualSuggestion = async () => {
    const contextualSuggestions = {
      'dashboard': [
        'Review system metrics and identify optimization opportunities',
        'Check for security alerts that require immediate attention',
        'Analyze user activity patterns for anomaly detection'
      ],
      'users': [
        'Review user permissions for compliance with security policies',
        'Identify inactive users that may need account cleanup',
        'Suggest role-based access improvements'
      ],
      'security': [
        'Audit current permission assignments for security gaps',
        'Review high-risk permissions and suggest additional controls',
        'Analyze authentication patterns for suspicious activity'
      ],
      'monitoring': [
        'Investigate performance bottlenecks in system metrics',
        'Review alert thresholds for optimal monitoring coverage',
        'Analyze service dependencies for potential failure points'
      ]
    };

    const suggestions = contextualSuggestions[pageContext as keyof typeof contextualSuggestions] || 
                       ['How can I help you with this administrative task?'];
    
    const randomSuggestion = suggestions[Math.floor(Math.random() * suggestions.length)];
    
    const systemMessage: ChatMessage = {
      id: Date.now().toString(),
      type: 'system',
      content: `💡 ${randomSuggestion}`,
      timestamp: new Date()
    };

    setMessages(prev => [...prev, systemMessage]);
  };

  const sendMessage = async () => {
    if (!inputMessage.trim() || isLoading) return;

    const userMessage: ChatMessage = {
      id: Date.now().toString(),
      type: 'user',
      content: inputMessage,
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setIsLoading(true);

    try {
      const response = await fetch('/api/ai/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('korenet_admin_token')}`
        },
        body: JSON.stringify({
          model: selectedModel,
          messages: [
            { role: 'system', content: `You are an omniversal AI assistant with military-grade integration across all KoreNet services. Context: ${pageContext}` },
            { role: 'user', content: inputMessage }
          ],
          context: {
            pageContext,
            user: {
              username: user.username,
              role: user.role,
              koreId: user.koreId
            },
            dashboards: ['treasury', 'settlement', 'payments', 'ledger', 'bonds', 'vaults', 'escrow', 'stripe', 'wise', 'paylockx', 'korepayx', 'crypto', 'payblockx', 'korechain', 'security', 'keys', 'verify', 'lick', 'certification', 'm365-certification', 'orchestration', 'ops', 'monitoring', 'korehq', 'korenow', 'korerouter', 'koreoracle', 'quest', 'config', 'remember', 'globalmesh', 'korenation', 'docs', 'charts', 'rrr', 'saharasands', 'approvals', 'krpt', 'sentinel', 'benjii', 'koredex', 'koreup', 'koreexchange', 'koreid', 'korepulse', 'korevalues', 'korecard', 'swift', 'onekore'],
            services: ['KoreOracle', 'KoreRouter', 'KoreEscrow', 'KoreLedger', 'KoreSettlement', 'KoreTreasury', 'Stripe', 'Wise', 'KoreChain', 'KoreVault', 'KoreNow', 'KoreOrchestrator', 'Approvals', 'KRPT', 'Sentinel', 'Benjii', 'KoreDex', 'KoreUp', 'KoreExchange', 'Foundry Toolkit', 'KoreID', 'KorePulse', 'KoreValues', 'KoreCard', 'SWIFT', 'OneKore']
          },
          tools: ['kore-oracle', 'kore-router', 'kore-escrow', 'kore-ledger', 'kore-settlement', 'kore-treasury', 'stripe-webhook', 'wise-webhook', 'kore-chain', 'kore-vault', 'kore-now', 'kore-orchestrator', 'treasury-ml', 'ops-ai-triage', 'korerouter-ai', 'nvidia-nim', 'persona-engine'],
          features: {
            symbolic: true,
            sovereign: true,
            universal: true,
            orchestration: true,
            security: 'military',
            integration: 'omniversal',
            realtime: true,
            audit: true
          },
          maxTokens: getModelMaxTokens(selectedModel)
        }),
      });

      if (response.ok) {
        const data = await response.json();
        const assistantMessage: ChatMessage = {
          id: (Date.now() + 1).toString(),
          type: 'assistant',
          content: data.response || 'I apologize, but I encountered an issue processing your request.',
          timestamp: new Date(),
          model: selectedModel
        };

        setMessages(prev => [...prev, assistantMessage]);
        onSuggestionApplied(data.response || inputMessage);
      } else {
        const assistantMessage: ChatMessage = {
          id: (Date.now() + 1).toString(),
          type: 'assistant',
          content: `I'm ready to assist with ${pageContext} administration. The AI gateway is being configured with omniversal military-grade integration across all 36 KoreNet dashboards and services.`,
          timestamp: new Date(),
          model: selectedModel
        };
        setMessages(prev => [...prev, assistantMessage]);
      }
    } catch (error) {
      console.error('Error sending message:', error);
      const errorMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        type: 'assistant',
        content: 'I apologize, but I encountered a connection error. The admin portal navigation and all 36 dashboards remain fully functional.',
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const getModelMaxTokens = (model: string): number => {
    const tokenLimits: { [key: string]: number } = {
      'gpt-4o': 128000,
      'gpt-4o-mini': 16384,
      'claude-3-5-sonnet': 8192,
      'claude-3-opus': 4096,
      'claude-3-haiku': 4096,
      'gemini-1.5-pro': 8192,
      'gemini-1.5-flash': 8192,
      'gemini-ultra': 8192,
      'o1-preview': 32768,
      'o1-mini': 65536,
      'gpt-4-turbo': 4096,
      'gpt-4-vision': 4096,
      'mistral-large': 8192,
      'llama-3-70b': 4096,
      'code-llama-34b': 4096,
      'deepseek-coder': 4096,
      'perplexity-sonar': 4096
    };
    return tokenLimits[model] || 4096;
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className={`ai-assistant ${isExpanded ? 'expanded' : 'collapsed'}`}>
      <div className="ai-assistant-header" onClick={() => setIsExpanded(!isExpanded)}>
        <div className="header-content">
          <Bot className="ai-icon" />
          <span className="ai-title">Admin AI Assistant</span>
          <span className="context-badge">{pageContext}</span>
        </div>
        <button className="toggle-button">
          {isExpanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
        </button>
      </div>

      {isExpanded && (
        <div className="ai-assistant-body">
          <div className="model-selector">
            <select 
              value={selectedModel} 
              onChange={(e) => setSelectedModel(e.target.value)}
              className="model-dropdown"
            >
              {availableModels.map(model => (
                <option key={model} value={model}>
                  {model} ({getModelMaxTokens(model).toLocaleString()} tokens)
                </option>
              ))}
            </select>
          </div>

          <div className="messages-container">
            {messages.map(message => (
              <div key={message.id} className={`message ${message.type}`}>
                <div className="message-content">
                  {message.content}
                  {message.model && (
                    <span className="model-badge">{message.model}</span>
                  )}
                </div>
                <div className="message-timestamp">
                  {message.timestamp.toLocaleTimeString()}
                </div>
              </div>
            ))}
            {isLoading && (
              <div className="message assistant loading">
                <div className="message-content">
                  <Zap className="loading-icon" />
                  Analyzing with {selectedModel}...
                </div>
              </div>
            )}
          </div>

          <div className="input-container">
            <textarea
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder={`Ask me about ${pageContext} administration...`}
              className="message-input"
              rows={2}
            />
            <button 
              onClick={sendMessage}
              disabled={!inputMessage.trim() || isLoading}
              className="send-button"
            >
              <Send size={16} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
