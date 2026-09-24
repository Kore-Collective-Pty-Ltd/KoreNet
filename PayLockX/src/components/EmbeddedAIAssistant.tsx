import React, { useState, useEffect } from 'react';
import { MessageCircle, Send, Minimize2, Maximize2, Bot, Zap } from 'lucide-react';

interface AIModels {
  [key: string]: {
    maxTokens: number;
    inputTokens: number;
  };
}

interface EmbeddedAIAssistantProps {
  pageContext: string;
  userAction: string;
  onSuggestionApplied: (suggestion: string) => void;
  availableModels: string[];
  modelConfigurations: AIModels;
}

interface ChatMessage {
  id: string;
  type: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: Date;
  model?: string;
}

export const EmbeddedAIAssistant: React.FC<EmbeddedAIAssistantProps> = ({
  pageContext,
  userAction,
  onSuggestionApplied,
  availableModels,
  modelConfigurations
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
      'vault-management': [
        'Consider implementing multi-signature approval for high-value transactions',
        'Review vault security settings and access permissions',
        'Set up automated compliance monitoring for regulatory requirements'
      ],
      'tactical-vault': [
        'Activate enhanced security protocols for military-grade operations',
        'Review L.I.V.E. system integration status',
        'Check quantum-resistant encryption settings'
      ],
      'autoboxx': [
        'Monitor all 7 protocol layers for optimal performance',
        'Review SNIFF SNIFF AI threat detection alerts',
        'Check FRONTLINERS module status and A.R.T.O.O. units'
      ]
    };

    const suggestions = contextualSuggestions[pageContext as keyof typeof contextualSuggestions] || 
                       ['How can I help you with this page?'];
    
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
      const modelConfig = modelConfigurations[selectedModel];
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model: selectedModel,
          prompt: inputMessage,
          context: pageContext,
          maxTokens: modelConfig.maxTokens,
          inputTokens: modelConfig.inputTokens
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
      }
    } catch (error) {
      console.error('Error sending message:', error);
      const errorMessage: ChatMessage = {
        id: (Date.now() + 1).toString(),
        type: 'assistant',
        content: 'I apologize, but I encountered a connection error. Please try again.',
        timestamp: new Date()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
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
          <span className="ai-title">KoreNet AI Assistant</span>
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
                  {model} ({modelConfigurations[model]?.inputTokens.toLocaleString()} tokens)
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
                  Thinking...
                </div>
              </div>
            )}
          </div>

          <div className="input-container">
            <textarea
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder={`Ask me anything about ${pageContext}...`}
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
