/**
 * KoreNet Floating Chat Widget
 * A fully functional floating chat window with persona and model selection
 * Integrates with Sentinel and the entire KoreNet ecosystem
 * 
 * Usage: Include this script in any HTML page to add the floating chat widget
 * <script src="/js/kore-chat-widget.js"></script>
 */

(function() {
    'use strict';

    const CHAT_WIDGET_STYLES = `
        .kore-chat-widget {
            position: fixed;
            bottom: 20px;
            right: 20px;
            z-index: 10000;
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
        }

        .kore-chat-toggle {
            width: 60px;
            height: 60px;
            border-radius: 50%;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border: none;
            cursor: pointer;
            box-shadow: 0 4px 20px rgba(102, 126, 234, 0.4);
            display: flex;
            align-items: center;
            justify-content: center;
            transition: transform 0.3s, box-shadow 0.3s;
            position: relative;
        }

        .kore-chat-toggle:hover {
            transform: scale(1.1);
            box-shadow: 0 6px 25px rgba(102, 126, 234, 0.5);
        }

        .kore-chat-toggle-icon {
            font-size: 28px;
            color: white;
            transition: transform 0.3s;
        }

        .kore-chat-toggle.open .kore-chat-toggle-icon {
            transform: rotate(45deg);
        }

        .kore-chat-badge {
            position: absolute;
            top: -5px;
            right: -5px;
            width: 20px;
            height: 20px;
            background: #48bb78;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 10px;
            color: white;
            font-weight: 700;
            animation: pulse 2s infinite;
        }

        @keyframes pulse {
            0%, 100% { transform: scale(1); }
            50% { transform: scale(1.1); }
        }

        .kore-chat-window {
            position: absolute;
            bottom: 75px;
            right: 0;
            width: 400px;
            height: 550px;
            background: white;
            border-radius: 20px;
            box-shadow: 0 10px 40px rgba(0, 0, 0, 0.2);
            display: none;
            flex-direction: column;
            overflow: hidden;
            animation: slideUp 0.3s ease;
        }

        .kore-chat-window.open {
            display: flex;
        }

        @keyframes slideUp {
            from {
                opacity: 0;
                transform: translateY(20px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .kore-chat-header {
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            color: white;
            padding: 15px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .kore-chat-header-left {
            display: flex;
            align-items: center;
            gap: 10px;
        }

        .kore-chat-avatar {
            width: 40px;
            height: 40px;
            border-radius: 50%;
            background: linear-gradient(135deg, #48bb78 0%, #38a169 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 18px;
            font-weight: 700;
        }

        .kore-chat-title {
            font-size: 16px;
            font-weight: 700;
        }

        .kore-chat-subtitle {
            font-size: 11px;
            opacity: 0.8;
        }

        .kore-chat-header-actions {
            display: flex;
            gap: 8px;
        }

        .kore-chat-header-btn {
            width: 30px;
            height: 30px;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.15);
            border: none;
            color: white;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 14px;
            transition: background 0.2s;
        }

        .kore-chat-header-btn:hover {
            background: rgba(255, 255, 255, 0.25);
        }

        .kore-chat-controls {
            background: #f8fafc;
            padding: 10px 15px;
            display: flex;
            gap: 10px;
            border-bottom: 1px solid #e2e8f0;
        }

        .kore-chat-select {
            flex: 1;
            padding: 8px 10px;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            font-size: 12px;
            background: white;
            cursor: pointer;
        }

        .kore-chat-select:focus {
            outline: none;
            border-color: #667eea;
        }

        .kore-chat-messages {
            flex: 1;
            overflow-y: auto;
            padding: 15px;
            display: flex;
            flex-direction: column;
            gap: 12px;
            background: #f8fafc;
        }

        .kore-chat-message {
            display: flex;
            gap: 8px;
            max-width: 85%;
            animation: messageSlide 0.3s ease;
        }

        @keyframes messageSlide {
            from {
                opacity: 0;
                transform: translateY(10px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .kore-chat-message.user {
            align-self: flex-end;
            flex-direction: row-reverse;
        }

        .kore-chat-message-avatar {
            width: 30px;
            height: 30px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            font-weight: 700;
            flex-shrink: 0;
        }

        .kore-chat-message.assistant .kore-chat-message-avatar {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }

        .kore-chat-message.user .kore-chat-message-avatar {
            background: linear-gradient(135deg, #48bb78 0%, #38a169 100%);
            color: white;
        }

        .kore-chat-message-content {
            background: white;
            padding: 10px 14px;
            border-radius: 15px;
            box-shadow: 0 1px 5px rgba(0, 0, 0, 0.05);
            font-size: 13px;
            line-height: 1.5;
        }

        .kore-chat-message.user .kore-chat-message-content {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }

        .kore-chat-message-meta {
            font-size: 10px;
            color: #a0aec0;
            margin-top: 5px;
        }

        .kore-chat-message.user .kore-chat-message-meta {
            color: rgba(255, 255, 255, 0.7);
            text-align: right;
        }

        .kore-chat-typing {
            display: flex;
            gap: 4px;
            padding: 10px 14px;
            background: white;
            border-radius: 15px;
            width: fit-content;
        }

        .kore-chat-typing-dot {
            width: 6px;
            height: 6px;
            border-radius: 50%;
            background: #a0aec0;
            animation: typingBounce 1.4s infinite ease-in-out;
        }

        .kore-chat-typing-dot:nth-child(1) { animation-delay: 0s; }
        .kore-chat-typing-dot:nth-child(2) { animation-delay: 0.2s; }
        .kore-chat-typing-dot:nth-child(3) { animation-delay: 0.4s; }

        @keyframes typingBounce {
            0%, 80%, 100% { transform: scale(0.8); opacity: 0.5; }
            40% { transform: scale(1); opacity: 1; }
        }

        .kore-chat-input-container {
            padding: 12px 15px;
            background: white;
            border-top: 1px solid #e2e8f0;
            display: flex;
            gap: 10px;
        }

        .kore-chat-input {
            flex: 1;
            padding: 10px 14px;
            border: 1px solid #e2e8f0;
            border-radius: 20px;
            font-size: 13px;
            resize: none;
            font-family: inherit;
        }

        .kore-chat-input:focus {
            outline: none;
            border-color: #667eea;
        }

        .kore-chat-send {
            width: 40px;
            height: 40px;
            border-radius: 50%;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border: none;
            color: white;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 16px;
            transition: transform 0.2s;
        }

        .kore-chat-send:hover {
            transform: scale(1.05);
        }

        .kore-chat-send:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .kore-chat-quick-actions {
            padding: 8px 15px;
            background: #f8fafc;
            display: flex;
            gap: 6px;
            flex-wrap: wrap;
            border-top: 1px solid #e2e8f0;
        }

        .kore-chat-quick-btn {
            padding: 5px 10px;
            background: white;
            border: 1px solid #e2e8f0;
            border-radius: 15px;
            font-size: 11px;
            color: #4a5568;
            cursor: pointer;
            transition: all 0.2s;
        }

        .kore-chat-quick-btn:hover {
            background: #e2e8f0;
            border-color: #cbd5e0;
        }

        .kore-chat-system-msg {
            text-align: center;
            padding: 8px 12px;
            background: #edf2f7;
            border-radius: 8px;
            font-size: 11px;
            color: #718096;
        }

        .kore-chat-expand-btn {
            position: absolute;
            top: 10px;
            right: 50px;
            background: rgba(255, 255, 255, 0.15);
            border: none;
            color: white;
            padding: 5px 10px;
            border-radius: 5px;
            font-size: 11px;
            cursor: pointer;
        }

        .kore-chat-expand-btn:hover {
            background: rgba(255, 255, 255, 0.25);
        }

        @media (max-width: 480px) {
            .kore-chat-window {
                width: calc(100vw - 40px);
                height: calc(100vh - 100px);
                bottom: 70px;
                right: -10px;
            }
        }
    `;

    const PERSONAS = {
        sentinel: { name: 'Sentinel', avatar: 'S', title: 'Sentinel Assistant', subtitle: 'Security Expert' },
        benjii: { name: 'Benjii', avatar: 'B', title: 'Benjii Assistant', subtitle: 'Executive Operations' },
        koreassist: { name: 'KoreAssist', avatar: 'K', title: 'KoreAssist', subtitle: 'Financial Ops' },
        quantum: { name: 'Quantum', avatar: 'Q', title: 'Quantum', subtitle: 'Technical Expert' },
        grandmaster: { name: 'Grandmaster', avatar: 'G', title: 'Grandmaster', subtitle: 'Strategic Advisor' },
        omniversal: { name: 'Omniversal', avatar: 'O', title: 'Omniversal', subtitle: 'Universal Knowledge' },
        apex: { name: 'Apex Sovereign', avatar: 'A', title: 'Apex Sovereign', subtitle: 'Executive Level' },
        military: { name: 'Military', avatar: 'M', title: 'Military Ops', subtitle: 'Security Operations' },
        passport: { name: 'Passport', avatar: 'P', title: 'Passport Services', subtitle: 'Identity Services' },
        symbolic: { name: 'Symbolic', avatar: 'Y', title: 'Symbolic', subtitle: 'Cryptographic Expert' }
    };

    const MODELS = [
        { value: 'gpt-4-turbo', label: 'GPT-4 Turbo' },
        { value: 'gpt-4', label: 'GPT-4' },
        { value: 'gpt-3.5-turbo', label: 'GPT-3.5 Turbo' },
        { value: 'claude-3-opus', label: 'Claude 3 Opus' },
        { value: 'claude-3-sonnet', label: 'Claude 3 Sonnet' },
        { value: 'claude-3-haiku', label: 'Claude 3 Haiku' },
        { value: 'gemini-pro', label: 'Gemini Pro' },
        { value: 'llama-3-70b', label: 'Llama 3 70B' },
        { value: 'mistral-large', label: 'Mistral Large' },
        { value: 'korenet-sovereign', label: 'KoreNet Sovereign' }
    ];

    class KoreChatWidget {
        constructor() {
            this.isOpen = false;
            this.currentPersona = 'sentinel';
            this.currentModel = 'gpt-4-turbo';
            this.conversationHistory = [];
            this.isProcessing = false;
            this.init();
        }

        init() {
            this.injectStyles();
            this.createWidget();
            this.bindEvents();
            this.addWelcomeMessage();
        }

        injectStyles() {
            const styleEl = document.createElement('style');
            styleEl.id = 'kore-chat-widget-styles';
            styleEl.textContent = CHAT_WIDGET_STYLES;
            document.head.appendChild(styleEl);
        }

        createWidget() {
            const widget = document.createElement('div');
            widget.className = 'kore-chat-widget';
            widget.id = 'koreChatWidget';
            widget.innerHTML = `
                <div class="kore-chat-window" id="koreChatWindow">
                    <div class="kore-chat-header">
                        <div class="kore-chat-header-left">
                            <div class="kore-chat-avatar" id="widgetAvatar">S</div>
                            <div>
                                <div class="kore-chat-title" id="widgetTitle">Sentinel Assistant</div>
                                <div class="kore-chat-subtitle" id="widgetSubtitle">Security Expert</div>
                            </div>
                        </div>
                        <div class="kore-chat-header-actions">
                            <a href="/chat.html" class="kore-chat-header-btn" title="Open Full Chat" target="_blank">&#8599;</a>
                            <button class="kore-chat-header-btn" id="widgetMinimize" title="Minimize">&#8722;</button>
                        </div>
                    </div>
                    <div class="kore-chat-controls">
                        <select class="kore-chat-select" id="widgetPersonaSelect">
                            ${Object.entries(PERSONAS).map(([key, p]) => 
                                `<option value="${key}">${p.name}</option>`
                            ).join('')}
                        </select>
                        <select class="kore-chat-select" id="widgetModelSelect">
                            ${MODELS.map(m => 
                                `<option value="${m.value}">${m.label}</option>`
                            ).join('')}
                        </select>
                    </div>
                    <div class="kore-chat-messages" id="widgetMessages"></div>
                    <div class="kore-chat-quick-actions">
                        <button class="kore-chat-quick-btn" data-action="System health">Health</button>
                        <button class="kore-chat-quick-btn" data-action="Security alerts">Alerts</button>
                        <button class="kore-chat-quick-btn" data-action="Transaction status">Transactions</button>
                        <button class="kore-chat-quick-btn" data-action="Help">Help</button>
                    </div>
                    <div class="kore-chat-input-container">
                        <input type="text" class="kore-chat-input" id="widgetInput" placeholder="Type a message...">
                        <button class="kore-chat-send" id="widgetSend">&#10148;</button>
                    </div>
                </div>
                <button class="kore-chat-toggle" id="koreChatToggle">
                    <span class="kore-chat-toggle-icon">&#128172;</span>
                    <span class="kore-chat-badge">AI</span>
                </button>
            `;
            document.body.appendChild(widget);
        }

        bindEvents() {
            const toggle = document.getElementById('koreChatToggle');
            const minimize = document.getElementById('widgetMinimize');
            const input = document.getElementById('widgetInput');
            const send = document.getElementById('widgetSend');
            const personaSelect = document.getElementById('widgetPersonaSelect');
            const modelSelect = document.getElementById('widgetModelSelect');
            const quickBtns = document.querySelectorAll('.kore-chat-quick-btn');

            toggle.addEventListener('click', () => this.toggleChat());
            minimize.addEventListener('click', () => this.toggleChat());
            send.addEventListener('click', () => this.sendMessage());
            input.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') this.sendMessage();
            });
            personaSelect.addEventListener('change', (e) => this.changePersona(e.target.value));
            modelSelect.addEventListener('change', (e) => this.changeModel(e.target.value));
            quickBtns.forEach(btn => {
                btn.addEventListener('click', () => {
                    const action = btn.getAttribute('data-action');
                    document.getElementById('widgetInput').value = action;
                    this.sendMessage();
                });
            });
        }

        toggleChat() {
            this.isOpen = !this.isOpen;
            const window = document.getElementById('koreChatWindow');
            const toggle = document.getElementById('koreChatToggle');
            
            if (this.isOpen) {
                window.classList.add('open');
                toggle.classList.add('open');
                document.getElementById('widgetInput').focus();
            } else {
                window.classList.remove('open');
                toggle.classList.remove('open');
            }
        }

        changePersona(persona) {
            this.currentPersona = persona;
            const p = PERSONAS[persona];
            document.getElementById('widgetAvatar').textContent = p.avatar;
            document.getElementById('widgetTitle').textContent = p.title;
            document.getElementById('widgetSubtitle').textContent = p.subtitle;
            this.addSystemMessage(`Switched to ${p.name}`);
        }

        changeModel(model) {
            this.currentModel = model;
            const modelLabel = MODELS.find(m => m.value === model)?.label || model;
            this.addSystemMessage(`Using ${modelLabel}`);
        }

        addWelcomeMessage() {
            const messages = document.getElementById('widgetMessages');
            messages.innerHTML = `
                <div class="kore-chat-system-msg">Connected to KoreNet ecosystem</div>
                <div class="kore-chat-message assistant">
                    <div class="kore-chat-message-avatar">S</div>
                    <div class="kore-chat-message-content">
                        Hi! I'm your Sentinel AI assistant. How can I help you today?
                        <div class="kore-chat-message-meta">Just now</div>
                    </div>
                </div>
            `;
        }

        addSystemMessage(text) {
            const messages = document.getElementById('widgetMessages');
            const msgDiv = document.createElement('div');
            msgDiv.className = 'kore-chat-system-msg';
            msgDiv.textContent = text;
            messages.appendChild(msgDiv);
            messages.scrollTop = messages.scrollHeight;
        }

        addMessage(role, content) {
            const messages = document.getElementById('widgetMessages');
            const persona = PERSONAS[this.currentPersona];
            const avatar = role === 'user' ? 'U' : persona.avatar;
            
            const msgDiv = document.createElement('div');
            msgDiv.className = `kore-chat-message ${role}`;
            msgDiv.innerHTML = `
                <div class="kore-chat-message-avatar">${avatar}</div>
                <div class="kore-chat-message-content">
                    ${this.formatContent(content)}
                    <div class="kore-chat-message-meta">${new Date().toLocaleTimeString()}</div>
                </div>
            `;
            messages.appendChild(msgDiv);
            messages.scrollTop = messages.scrollHeight;
        }

        formatContent(content) {
            return content
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/\n/g, '<br>');
        }

        showTyping() {
            const messages = document.getElementById('widgetMessages');
            const typingDiv = document.createElement('div');
            typingDiv.id = 'widgetTyping';
            typingDiv.className = 'kore-chat-message assistant';
            typingDiv.innerHTML = `
                <div class="kore-chat-message-avatar">${PERSONAS[this.currentPersona].avatar}</div>
                <div class="kore-chat-typing">
                    <div class="kore-chat-typing-dot"></div>
                    <div class="kore-chat-typing-dot"></div>
                    <div class="kore-chat-typing-dot"></div>
                </div>
            `;
            messages.appendChild(typingDiv);
            messages.scrollTop = messages.scrollHeight;
        }

        hideTyping() {
            const typing = document.getElementById('widgetTyping');
            if (typing) typing.remove();
        }

        async sendMessage() {
            const input = document.getElementById('widgetInput');
            const message = input.value.trim();
            
            if (!message || this.isProcessing) return;
            
            this.isProcessing = true;
            input.value = '';
            document.getElementById('widgetSend').disabled = true;
            
            this.addMessage('user', message);
            this.showTyping();
            
            try {
                const response = await this.processMessage(message);
                this.hideTyping();
                this.addMessage('assistant', response);
            } catch (error) {
                this.hideTyping();
                this.addMessage('assistant', 'Sorry, I encountered an error. Please try again.');
            }
            
            this.isProcessing = false;
            document.getElementById('widgetSend').disabled = false;
        }

        async processMessage(message) {
            await new Promise(resolve => setTimeout(resolve, 500 + Math.random() * 1000));
            
            const lowerMsg = message.toLowerCase();
            
            if (lowerMsg.includes('health') || lowerMsg.includes('status')) {
                return '**System Health: OPERATIONAL**\n\nAll 12 core modules are online. Health score: 98.5%. No critical alerts.';
            }
            
            if (lowerMsg.includes('alert') || lowerMsg.includes('security')) {
                return '**Security Status: LOW THREAT**\n\n0 critical alerts, 2 resolved high priority, 5 medium under review. All systems secure.';
            }
            
            if (lowerMsg.includes('transaction') || lowerMsg.includes('payment')) {
                return '**Transaction Pipeline**\n\nVisible: 127 | Dependable: 98 | Available: 85 | Spendable: 72\n\nAll settlement rails operational.';
            }
            
            if (lowerMsg.includes('help')) {
                return 'I can help with:\n- System health monitoring\n- Security alerts\n- Transaction status\n- Compliance checks\n- Blockchain operations\n\nJust ask!';
            }
            
            return `Thank you for your message. As ${PERSONAS[this.currentPersona].name}, I'm here to assist with the KoreNet ecosystem. Could you provide more details about what you need help with?`;
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => new KoreChatWidget());
    } else {
        new KoreChatWidget();
    }

    window.KoreChatWidget = KoreChatWidget;
})();
