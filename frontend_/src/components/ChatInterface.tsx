import React, { useState, useEffect, useRef } from 'react';
import './ChatInterface.css';

interface ChatMessage {
  messageId: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  model?: string;
  personaName?: string;
}

interface ChatSession {
  sessionId: string;
  sessionName: string;
  createdAt: string;
  defaultModel: string;
  defaultPersona: string;
}

interface ChatInterfaceProps {
  user: {
    email: string;
    username: string;
    token: string;
    isVIP: boolean;
    permissions: string[];
  };
}

const ChatInterface: React.FC<ChatInterfaceProps> = ({ user }) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [currentSession, setCurrentSession] = useState<ChatSession | null>(null);
  const [inputMessage, setInputMessage] = useState('');
  const [selectedModel, setSelectedModel] = useState('gpt-4o');
  const [selectedPersona, setSelectedPersona] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const availableModels = [
    'gpt-4o', 'gpt-4o-mini', 'gpt-5', 'gpt-4.5-preview',
    'claude-3.5-sonnet', 'claude-3-opus', 'gemini-1.5-pro',
    'gemini-1.5-flash', 'world-class-expert', 'banking-specialist'
  ];

  const availablePersonas = [
    'Bryan Fury', 'Inspector Gadget', 'Banking Specialist',
    'Compliance Expert', 'Security Architect'
  ];

  useEffect(() => {
    loadSessions();
  }, [user.email]);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const loadSessions = async () => {
    try {
      const response = await fetch('/api/chat/sessions', {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        setSessions(data.sessions || []);
        if (data.sessions && data.sessions.length > 0) {
          setCurrentSession(data.sessions[0]);
          loadChatHistory(data.sessions[0].sessionId);
        }
      }
    } catch (error) {
      console.error('Error loading sessions:', error);
    }
  };

  const loadChatHistory = async (sessionId: string) => {
    try {
      const response = await fetch(`/api/chat/history/${sessionId}`, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        setMessages(data.messages || []);
      }
    } catch (error) {
      console.error('Error loading chat history:', error);
    }
  };

  const createNewSession = async () => {
    try {
      const response = await fetch('/api/chat/session', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        },
        body: JSON.stringify({
          userId: user.email,
          sessionName: `Chat Session ${new Date().toLocaleString()}`,
          defaultModel: selectedModel,
          defaultPersona: selectedPersona
        })
      });

      if (response.ok) {
        const newSession = await response.json();
        setSessions(prev => [newSession, ...prev]);
        setCurrentSession(newSession);
        setMessages([]);
      }
    } catch (error) {
      setError('Failed to create new session');
      console.error('Error creating session:', error);
    }
  };

  const sendMessage = async () => {
    if (!inputMessage.trim() || !currentSession) return;

    const userMessage: ChatMessage = {
      messageId: `user-${Date.now()}`,
      role: 'user',
      content: inputMessage,
      timestamp: new Date().toISOString()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setLoading(true);

    try {
      const response = await fetch('/api/chat/send', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        },
        body: JSON.stringify({
          sessionId: currentSession.sessionId,
          message: inputMessage,
          model: selectedModel,
          personaName: selectedPersona,
          parameters: {}
        })
      });

      if (response.ok) {
        const data = await response.json();
        const assistantMessage: ChatMessage = {
          messageId: data.messageId,
          role: 'assistant',
          content: data.response,
          timestamp: data.timestamp,
          model: data.model,
          personaName: data.personaName
        };
        setMessages(prev => [...prev, assistantMessage]);
      } else {
        throw new Error('Failed to send message');
      }
    } catch (error) {
      setError('Failed to send message');
      console.error('Error sending message:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="chat-interface-container">
      <div className="chat-sidebar">
        <div className="chat-controls">
          <h3>Chat Sessions</h3>
          <button onClick={createNewSession} className="new-session-btn">
            New Session
          </button>
        </div>

        <div className="sessions-list">
          {sessions.map(session => (
            <div
              key={session.sessionId}
              className={`session-item ${currentSession?.sessionId === session.sessionId ? 'active' : ''}`}
              onClick={() => {
                setCurrentSession(session);
                loadChatHistory(session.sessionId);
              }}
            >
              <div className="session-name">{session.sessionName}</div>
              <div className="session-date">
                {new Date(session.createdAt).toLocaleDateString()}
              </div>
            </div>
          ))}
        </div>

        <div className="model-selection">
          <h4>AI Model</h4>
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="model-select"
          >
            {availableModels.map(model => (
              <option key={model} value={model}>
                {model}
              </option>
            ))}
          </select>

          <h4>Persona</h4>
          <select
            value={selectedPersona}
            onChange={(e) => setSelectedPersona(e.target.value)}
            className="persona-select"
          >
            <option value="">No Persona</option>
            {availablePersonas.map(persona => (
              <option key={persona} value={persona}>
                {persona}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="chat-main">
        <div className="chat-header">
          <h2>
            {currentSession ? currentSession.sessionName : 'Select a Chat Session'}
          </h2>
          {selectedPersona && (
            <div className="active-persona">
              Persona: {selectedPersona}
            </div>
          )}
        </div>

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

        <div className="messages-container">
          {messages.map(message => (
            <div
              key={message.messageId}
              className={`message ${message.role}`}
            >
              <div className="message-header">
                <span className="message-role">
                  {message.role === 'user' ? user.username : (message.personaName || 'Assistant')}
                </span>
                <span className="message-timestamp">
                  {new Date(message.timestamp).toLocaleTimeString()}
                </span>
                {message.model && (
                  <span className="message-model">
                    {message.model}
                  </span>
                )}
              </div>
              <div className="message-content">
                {message.content}
              </div>
            </div>
          ))}
          {loading && (
            <div className="message assistant loading">
              <div className="message-header">
                <span className="message-role">
                  {selectedPersona || 'Assistant'}
                </span>
              </div>
              <div className="message-content">
                <div className="typing-indicator">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="chat-input-container">
          <div className="chat-input-wrapper">
            <textarea
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              onKeyPress={handleKeyPress}
              placeholder="Type your message here... (Press Enter to send, Shift+Enter for new line)"
              className="chat-input"
              rows={3}
              disabled={loading || !currentSession}
            />
            <button
              onClick={sendMessage}
              disabled={loading || !inputMessage.trim() || !currentSession}
              className="send-btn"
            >
              {loading ? 'Sending...' : 'Send'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatInterface;
