/**
 * KoreUnified.js - Unified SDK for all KoreNet sites and dashboards
 * Provides: Chat, Authentication, Navigation, Notifications, KoreCard integration
 * Military-grade security with JWT + LICK authentication
 * Version: 7.7.7
 */

(function(window) {
    'use strict';

    const KoreUnified = {
        version: '7.7.7',
        config: {
            apiBaseUrl: 'https://api.korenet.cloud',
            chatHubUrl: '/chatHub',
            tokenEndpoint: '/api/chat/token',
            theme: 'default',
            vipMode: false
        },
        
        chat: null,
        connection: null,
        sessionId: null,
        isConnected: false,
        
        /**
         * Initialize the unified SDK
         */
        init: function(options) {
            Object.assign(this.config, options || {});
            
            console.log(`[KoreUnified] Initializing v${this.version}`);
            
            const chatContainer = document.getElementById('kore-chat');
            if (chatContainer) {
                this.initChat(chatContainer);
            }
            
            this.initUnifiedHeader();
            
            this.initNotifications();
            
            return this;
        },
        
        /**
         * Initialize chat widget
         */
        initChat: async function(container) {
            try {
                console.log('[KoreUnified] Initializing chat widget');
                
                const token = await this.getChatToken();
                
                this.connection = new signalR.HubConnectionBuilder()
                    .withUrl(`${this.config.apiBaseUrl}${this.config.chatHubUrl}`, {
                        accessTokenFactory: () => token
                    })
                    .withAutomaticReconnect()
                    .configureLogging(signalR.LogLevel.Information)
                    .build();
                
                this.setupChatHandlers();
                
                await this.connection.start();
                console.log('[KoreUnified] Chat connection established');
                this.isConnected = true;
                
                this.renderChatUI(container);
                
            } catch (error) {
                console.error('[KoreUnified] Chat initialization failed:', error);
                this.showError(container, 'Failed to initialize chat. Please refresh the page.');
            }
        },
        
        /**
         * Get ephemeral chat token
         */
        getChatToken: async function() {
            try {
                const response = await fetch(`${this.config.apiBaseUrl}${this.config.tokenEndpoint}`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${this.getAuthToken()}`
                    },
                    body: JSON.stringify({
                        pageId: this.config.pageId,
                        vaultId: this.config.vaultId
                    })
                });
                
                if (!response.ok) {
                    throw new Error('Failed to get chat token');
                }
                
                const data = await response.json();
                return data.token;
                
            } catch (error) {
                console.error('[KoreUnified] Token fetch failed:', error);
                throw error;
            }
        },
        
        /**
         * Setup chat event handlers
         */
        setupChatHandlers: function() {
            this.connection.on('SessionInitialized', (data) => {
                console.log('[KoreUnified] Session initialized:', data.sessionId);
                this.sessionId = data.sessionId;
                this.updatePersonaList(data.availablePersonas);
            });
            
            this.connection.on('MessageReceived', (data) => {
                console.log('[KoreUnified] Message received from', data.persona);
                this.appendMessage('assistant', data.response, data.persona);
            });
            
            this.connection.on('MessageError', (data) => {
                console.error('[KoreUnified] Message error:', data.error);
                this.appendMessage('system', 'Error: ' + data.error, 'System');
            });
            
            this.connection.on('Notification', (data) => {
                console.log('[KoreUnified] Notification:', data);
                this.showNotification(data);
            });
            
            this.connection.onreconnecting(() => {
                console.log('[KoreUnified] Reconnecting...');
                this.isConnected = false;
            });
            
            this.connection.onreconnected(() => {
                console.log('[KoreUnified] Reconnected');
                this.isConnected = true;
            });
            
            this.connection.onclose(() => {
                console.log('[KoreUnified] Connection closed');
                this.isConnected = false;
            });
        },
        
        /**
         * Render chat UI
         */
        renderChatUI: function(container) {
            const theme = this.config.vipMode ? 'vip' : 'default';
            
            container.innerHTML = `
                <div class="kore-chat-widget kore-theme-${theme}">
                    <div class="kore-chat-header">
                        <div class="kore-chat-title">
                            <span class="kore-chat-icon">💬</span>
                            <span>KoreNet Assistant</span>
                        </div>
                        <div class="kore-chat-controls">
                            <button class="kore-btn-minimize" onclick="KoreUnified.toggleChat()">−</button>
                            <button class="kore-btn-close" onclick="KoreUnified.closeChat()">×</button>
                        </div>
                    </div>
                    
                    <div class="kore-persona-selector">
                        <label>Persona:</label>
                        <select id="kore-persona-select" class="kore-select">
                            <option value="Benjii">Benjii</option>
                            <option value="Sentinel.Compliance">Sentinel Compliance</option>
                            <option value="Sentinel.Security">Sentinel Security</option>
                            <option value="Sentinel.Finance">Sentinel Finance</option>
                            <option value="KoreCard.Assistant">KoreCard Assistant</option>
                            <option value="Quest.Guide">Quest Guide</option>
                            <option value="KoreHQ.Advisor">KoreHQ Advisor</option>
                        </select>
                    </div>
                    
                    <div class="kore-chat-messages" id="kore-chat-messages">
                        <div class="kore-message kore-message-system">
                            <div class="kore-message-content">
                                Welcome to KoreNet! How can I assist you today?
                            </div>
                        </div>
                    </div>
                    
                    <div class="kore-chat-input">
                        <textarea 
                            id="kore-chat-textarea" 
                            class="kore-textarea" 
                            placeholder="Type your message..."
                            rows="2"
                        ></textarea>
                        <button 
                            id="kore-chat-send" 
                            class="kore-btn-send"
                            onclick="KoreUnified.sendMessage()"
                        >
                            Send
                        </button>
                    </div>
                    
                    <div class="kore-chat-status">
                        <span class="kore-status-indicator ${this.isConnected ? 'connected' : 'disconnected'}"></span>
                        <span class="kore-status-text">${this.isConnected ? 'Connected' : 'Disconnected'}</span>
                    </div>
                </div>
            `;
            
            const textarea = document.getElementById('kore-chat-textarea');
            textarea.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendMessage();
                }
            });
        },
        
        /**
         * Send message to selected persona
         */
        sendMessage: async function() {
            const textarea = document.getElementById('kore-chat-textarea');
            const personaSelect = document.getElementById('kore-persona-select');
            
            const message = textarea.value.trim();
            if (!message) return;
            
            const persona = personaSelect.value;
            
            this.appendMessage('user', message, 'You');
            
            textarea.value = '';
            
            try {
                await this.connection.invoke('SendMessage', {
                    sessionId: this.sessionId,
                    persona: persona,
                    message: message,
                    context: {
                        pageId: this.config.pageId,
                        vaultId: this.config.vaultId,
                        timestamp: new Date().toISOString()
                    },
                    vaultId: this.config.vaultId,
                    pageId: this.config.pageId
                });
                
            } catch (error) {
                console.error('[KoreUnified] Send message failed:', error);
                this.appendMessage('system', 'Failed to send message. Please try again.', 'System');
            }
        },
        
        /**
         * Append message to chat UI
         */
        appendMessage: function(role, content, sender) {
            const messagesContainer = document.getElementById('kore-chat-messages');
            if (!messagesContainer) return;
            
            const messageDiv = document.createElement('div');
            messageDiv.className = `kore-message kore-message-${role}`;
            
            const senderSpan = document.createElement('div');
            senderSpan.className = 'kore-message-sender';
            senderSpan.textContent = sender;
            
            const contentDiv = document.createElement('div');
            contentDiv.className = 'kore-message-content';
            contentDiv.textContent = content;
            
            const timeSpan = document.createElement('div');
            timeSpan.className = 'kore-message-time';
            timeSpan.textContent = new Date().toLocaleTimeString();
            
            messageDiv.appendChild(senderSpan);
            messageDiv.appendChild(contentDiv);
            messageDiv.appendChild(timeSpan);
            
            messagesContainer.appendChild(messageDiv);
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        },
        
        /**
         * Update persona list
         */
        updatePersonaList: function(personas) {
            const select = document.getElementById('kore-persona-select');
            if (!select) return;
            
            select.innerHTML = '';
            personas.forEach(persona => {
                const option = document.createElement('option');
                option.value = persona;
                option.textContent = persona.replace('.', ' ');
                select.appendChild(option);
            });
        },
        
        /**
         * Initialize unified header
         */
        initUnifiedHeader: function() {
            const header = document.createElement('div');
            header.className = 'kore-unified-header';
            header.innerHTML = `
                <div class="kore-header-logo">
                    <img src="/images/korenet-logo.png" alt="KoreNet" />
                    <span>KoreNet</span>
                </div>
                <nav class="kore-header-nav">
                    <a href="/dashboard">Dashboard</a>
                    <a href="/vaults">Vaults</a>
                    <a href="/cards">Cards</a>
                    <a href="/payments">Payments</a>
                    <a href="/compliance">Compliance</a>
                    ${this.config.vipMode ? '<a href="/vip">VIP Portal</a>' : ''}
                </nav>
                <div class="kore-header-user">
                    <span class="kore-user-name">${this.getUserName()}</span>
                    <button class="kore-btn-logout" onclick="KoreUnified.logout()">Logout</button>
                </div>
            `;
            
            document.body.insertBefore(header, document.body.firstChild);
        },
        
        /**
         * Initialize notifications
         */
        initNotifications: function() {
            const container = document.createElement('div');
            container.id = 'kore-notifications';
            container.className = 'kore-notifications-container';
            document.body.appendChild(container);
        },
        
        /**
         * Show notification
         */
        showNotification: function(data) {
            const container = document.getElementById('kore-notifications');
            if (!container) return;
            
            const notification = document.createElement('div');
            notification.className = 'kore-notification';
            notification.innerHTML = `
                <div class="kore-notification-title">${data.title || 'Notification'}</div>
                <div class="kore-notification-message">${data.message}</div>
                <button class="kore-notification-close" onclick="this.parentElement.remove()">×</button>
            `;
            
            container.appendChild(notification);
            
            setTimeout(() => {
                notification.remove();
            }, 5000);
        },
        
        /**
         * Show error
         */
        showError: function(container, message) {
            container.innerHTML = `
                <div class="kore-error">
                    <div class="kore-error-icon">⚠️</div>
                    <div class="kore-error-message">${message}</div>
                </div>
            `;
        },
        
        /**
         * Get auth token from storage
         */
        getAuthToken: function() {
            return localStorage.getItem('kore_auth_token') || '';
        },
        
        /**
         * Get user name
         */
        getUserName: function() {
            return localStorage.getItem('kore_user_name') || 'User';
        },
        
        /**
         * Toggle chat visibility
         */
        toggleChat: function() {
            const widget = document.querySelector('.kore-chat-widget');
            if (widget) {
                widget.classList.toggle('minimized');
            }
        },
        
        /**
         * Close chat
         */
        closeChat: function() {
            const widget = document.querySelector('.kore-chat-widget');
            if (widget) {
                widget.style.display = 'none';
            }
        },
        
        /**
         * Logout
         */
        logout: function() {
            localStorage.removeItem('kore_auth_token');
            localStorage.removeItem('kore_user_name');
            window.location.href = '/login';
        }
    };
    
    window.KoreUnified = KoreUnified;
    
    if (window.KoreUnifiedConfig) {
        document.addEventListener('DOMContentLoaded', () => {
            KoreUnified.init(window.KoreUnifiedConfig);
        });
    }
    
})(window);
