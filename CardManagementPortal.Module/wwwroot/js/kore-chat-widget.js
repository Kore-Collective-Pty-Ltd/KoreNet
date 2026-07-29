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

    // API base: same-origin by default; override with window.KORE_CHAT_API_BASE
    // (e.g. 'https://api.korenet.cloud') on sites that do not proxy /api/v1.
    const API_BASE = (window.KORE_CHAT_API_BASE || '').replace(/\/$/, '');
    const STORE_KEY = 'koreChatWidget.v2';

    // Full KoreNet sovereign fleet roster (static fallback). At runtime the
    // widget also fetches GET /api/v1/fleet/agents and merges any additional
    // agents so the selector always reflects the live fleet.
    let PERSONAS = {
        'koreassist':             { name: 'KoreAssist',            avatar: 'K', subtitle: 'Financial Ops Assistant' },
        'sovereign-cloud':        { name: 'Sovereign Cloud',       avatar: 'S', subtitle: 'Apex Operational Intelligence' },
        'copilot-prime':          { name: 'Copilot Prime',         avatar: 'C', subtitle: 'Autonomous Engineering' },
        'benjii-prime':           { name: 'Benjii Prime',          avatar: 'B', subtitle: 'Strategic Orchestrator' },
        'the-commander':          { name: 'The Commander',         avatar: 'C', subtitle: 'Sovereign Operations' },
        'admiral-togo':           { name: 'Admiral Togo',          avatar: 'A', subtitle: 'Fleet Commander' },
        'sentinel':               { name: 'Sentinel',              avatar: 'S', subtitle: 'Security Guardian' },
        'the-oracle':             { name: 'The Oracle',            avatar: 'O', subtitle: 'Predictive Analytics' },
        'the-scribe':             { name: 'The Scribe',            avatar: 'S', subtitle: 'Audit Records' },
        'inspector-gadget':       { name: 'Inspector Gadget',      avatar: 'I', subtitle: 'Audit & Compliance' },
        'lord-vader':             { name: 'Lord Vader',            avatar: 'V', subtitle: 'Banking Operations' },
        'emperor-satoshi':        { name: 'Emperor Satoshi',       avatar: 'E', subtitle: 'BTC Settlement' },
        'krypto':                 { name: 'Krypto',                avatar: 'K', subtitle: 'Crypto Rails' },
        'lex':                    { name: 'Lex',                   avatar: 'L', subtitle: 'Legal & Compliance' },
        'the-jurist':             { name: 'The Jurist',            avatar: 'J', subtitle: 'Legal Authority' },
        'the-dominatrix':         { name: 'The Dominatrix',        avatar: 'D', subtitle: 'Compliance Enforcer' },
        'livinci-codex':          { name: 'LiVinci Codex',         avatar: 'L', subtitle: 'AI/ML Orchestrator' },
        'livinci':                { name: 'Livinci',               avatar: 'L', subtitle: 'Creative Intelligence' },
        'mass':                   { name: 'MASS',                  avatar: 'M', subtitle: 'Fleet Surveillance' },
        'the-tart':               { name: 'The Tart',              avatar: 'T', subtitle: 'Data Intelligence' },
        'korenet-fleet':          { name: 'KoreNet Fleet Intel',   avatar: 'F', subtitle: 'Operational SITREP' },
        'koremesh':               { name: 'KoreMesh',              avatar: 'M', subtitle: 'Mesh Networking' },
        'korehq':                 { name: 'KoreHQ',                avatar: 'H', subtitle: 'Command Centre' },
        'hachiko':                { name: 'Hachiko',               avatar: 'H', subtitle: 'Uptime Watchdog' },
        'hummingbird':            { name: 'Hummingbird',           avatar: 'H', subtitle: 'Payment Pulse' },
        'sniff-sniff':            { name: 'Sniff Sniff',           avatar: 'S', subtitle: 'Anomaly Detection' },
        'ananzi':                 { name: 'Ananzi',                avatar: 'A', subtitle: 'Chaos Engineering' },
        'bob-the-builder':        { name: 'Bob The Builder',       avatar: 'B', subtitle: 'Infrastructure' },
        'bryan-fury':             { name: 'Bryan Fury',            avatar: 'B', subtitle: 'Architect' },
        'king-kong':              { name: 'King Kong',             avatar: 'K', subtitle: 'Bulk Processing' },
        'captain-balto':          { name: 'Captain Balto',         avatar: 'B', subtitle: 'Frontier Treasury' },
        'captain-benton':         { name: 'Captain Benton',        avatar: 'B', subtitle: 'Tactical Ops' },
        'eternal-dragon-kingdom': { name: 'Eternal Dragon Kingdom', avatar: 'D', subtitle: 'Sovereign Dominion' },
        'quantum-satellite-mesh': { name: 'Quantum Satellite Mesh', avatar: 'Q', subtitle: 'Out-of-Band Relay' },
        'anna':                   { name: 'Anna',                  avatar: 'A', subtitle: 'Account Analytics' },
        'bunny':                  { name: 'Bunny',                 avatar: 'B', subtitle: 'Frontline Triage' },
        'frontliners':            { name: 'Frontliners',           avatar: 'F', subtitle: 'First Response' },
        'hardkore-team':          { name: 'HardKore Team',         avatar: 'H', subtitle: 'Incident Tiger Team' },
        'tokoloshe':              { name: 'Tokoloshe',             avatar: 'T', subtitle: 'Trickster Intelligence' },
        'autonomous-operator':    { name: 'Autonomous Operator',   avatar: 'A', subtitle: 'Self-Healing Operator' }
    };

    const MODELS = [
        { value: '', label: 'Default (server)' },
        { value: 'gpt-4o', label: 'GPT-4o' },
        { value: 'gpt-4-turbo', label: 'GPT-4 Turbo' },
        { value: 'gpt-4', label: 'GPT-4' },
        { value: 'gpt-4o-mini', label: 'GPT-4o mini' },
        { value: 'claude-3-opus', label: 'Claude 3 Opus' },
        { value: 'claude-3-sonnet', label: 'Claude 3 Sonnet' },
        { value: 'korenet-sovereign', label: 'KoreNet Sovereign' }
    ];

    class KoreChatWidget {
        constructor() {
            const saved = this.loadState();
            this.isOpen = false;
            this.currentPersona = (saved && PERSONAS[saved.persona]) ? saved.persona : 'koreassist';
            this.currentModel = (saved && saved.model !== undefined) ? saved.model : '';
            this.conversationHistory = (saved && Array.isArray(saved.history)) ? saved.history : [];
            this.isProcessing = false;
            this.init();
        }

        init() {
            this.injectStyles();
            this.createWidget();
            this.bindEvents();
            this.renderConversation();
            this.loadRoster();
        }

        uuid() {
            if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
            return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
                const r = Math.random() * 16 | 0;
                return (c === 'x' ? r : (r & 0x3 | 0x8)).toString(16);
            });
        }

        loadState() {
            try { return JSON.parse(localStorage.getItem(STORE_KEY) || 'null'); }
            catch (e) { return null; }
        }

        saveState() {
            try {
                localStorage.setItem(STORE_KEY, JSON.stringify({
                    persona: this.currentPersona,
                    model: this.currentModel,
                    history: this.conversationHistory.slice(-40)
                }));
            } catch (e) { /* storage full/unavailable: non-fatal */ }
        }

        async loadRoster() {
            try {
                const resp = await fetch(`${API_BASE}/api/v1/fleet/agents`, {
                    headers: { 'Accept': 'application/json' },
                    signal: AbortSignal.timeout(6000)
                });
                if (!resp.ok) return;
                const data = await resp.json();
                const list = (data && (data.agents || data.manifestAgents)) || [];
                let added = 0;
                list.forEach(a => {
                    const id = String(a.id || a.agentId || a.agent_id || a.name || '').trim()
                        .toLowerCase().replace(/\s+/g, '-');
                    if (!id) return;
                    const name = a.displayName || a.name || a.title || id;
                    if (!PERSONAS[id]) {
                        PERSONAS[id] = {
                            name: name,
                            avatar: String(name).charAt(0).toUpperCase(),
                            subtitle: a.role || a.agentType || a.agent_type || a.subtitle || 'Fleet Agent'
                        };
                        added++;
                    }
                });
                if (added > 0) this.repopulatePersonas();
            } catch (e) { /* offline / not proxied: static roster stands */ }
        }

        repopulatePersonas() {
            const sel = document.getElementById('widgetPersonaSelect');
            if (!sel) return;
            const current = this.currentPersona;
            sel.innerHTML = Object.entries(PERSONAS)
                .sort((a, b) => a[1].name.localeCompare(b[1].name))
                .map(([key, p]) => `<option value="${key}">${p.name}</option>`).join('');
            sel.value = current;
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
                            <div class="kore-chat-avatar" id="widgetAvatar">K</div>
                            <div>
                                <div class="kore-chat-title" id="widgetTitle">KoreAssist</div>
                                <div class="kore-chat-subtitle" id="widgetSubtitle">Financial Ops Assistant</div>
                            </div>
                        </div>
                        <div class="kore-chat-header-actions">
                            <button class="kore-chat-header-btn" id="widgetClear" title="Clear conversation">&#128465;</button>
                            <a href="/chat.html" class="kore-chat-header-btn" title="Open Full Chat" target="_blank">&#8599;</a>
                            <button class="kore-chat-header-btn" id="widgetMinimize" title="Minimize">&#8722;</button>
                        </div>
                    </div>
                    <div class="kore-chat-controls">
                        <select class="kore-chat-select" id="widgetPersonaSelect">
<<<<<<< HEAD
                            ${Object.entries(PERSONAS).sort((a, b) => a[1].name.localeCompare(b[1].name)).map(([key, p]) =>
=======
                            ${Object.entries(PERSONAS).sort((a, b) => a[1].name.localeCompare(b[1].name)).map(([key, p]) => 
>>>>>>> origin/main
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
            const clear = document.getElementById('widgetClear');
            const input = document.getElementById('widgetInput');
            const send = document.getElementById('widgetSend');
            const personaSelect = document.getElementById('widgetPersonaSelect');
            const modelSelect = document.getElementById('widgetModelSelect');
            const quickBtns = document.querySelectorAll('.kore-chat-quick-btn');

            toggle.addEventListener('click', () => this.toggleChat());
            minimize.addEventListener('click', () => this.toggleChat());
            if (clear) clear.addEventListener('click', () => this.clearConversation());
            send.addEventListener('click', () => this.sendMessage());
            input.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    this.sendMessage();
                }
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
            const p = PERSONAS[persona];
            if (!p) return;
            this.currentPersona = persona;
            document.getElementById('widgetAvatar').textContent = p.avatar;
            document.getElementById('widgetTitle').textContent = p.name;
            document.getElementById('widgetSubtitle').textContent = p.subtitle;
            this.saveState();
            this.addSystemMessage(`Switched to ${p.name}`);
        }

        changeModel(model) {
            this.currentModel = model;
            this.saveState();
            const modelLabel = MODELS.find(m => m.value === model)?.label || model || 'Default';
            this.addSystemMessage(`Using ${modelLabel}`);
        }

        renderConversation() {
            const messages = document.getElementById('widgetMessages');
            if (!messages) return;
            const p = PERSONAS[this.currentPersona] || PERSONAS['koreassist'];
            document.getElementById('widgetAvatar').textContent = p.avatar;
            document.getElementById('widgetTitle').textContent = p.name;
            document.getElementById('widgetSubtitle').textContent = p.subtitle;
            const sel = document.getElementById('widgetPersonaSelect');
            if (sel) sel.value = this.currentPersona;
            const msel = document.getElementById('widgetModelSelect');
            if (msel) msel.value = this.currentModel;
            if (!this.conversationHistory.length) { this.addWelcomeMessage(); return; }
            messages.innerHTML = '<div class="kore-chat-system-msg">Connected to KoreNet ecosystem</div>';
            this.conversationHistory.forEach(m => this.renderMessage(m.role, m.content));
        }

        clearConversation() {
            this.conversationHistory = [];
            this.saveState();
            const messages = document.getElementById('widgetMessages');
            if (messages) messages.innerHTML = '';
            this.addWelcomeMessage();
        }

        addWelcomeMessage() {
            const messages = document.getElementById('widgetMessages');
            const p = PERSONAS[this.currentPersona] || PERSONAS['koreassist'];
            messages.innerHTML = `
                <div class="kore-chat-system-msg">Connected to KoreNet ecosystem &middot; ${Object.keys(PERSONAS).length} agents available</div>
                <div class="kore-chat-message assistant">
                    <div class="kore-chat-message-avatar">${p.avatar}</div>
                    <div class="kore-chat-message-content">
                        Hi! I'm ${p.name} (${p.subtitle}). How can I help you today?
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
            this.conversationHistory.push({ role, content });
            if (this.conversationHistory.length > 40) {
                this.conversationHistory = this.conversationHistory.slice(-40);
            }
            this.saveState();
            this.renderMessage(role, content);
        }

        renderMessage(role, content) {
            const messages = document.getElementById('widgetMessages');
            const persona = PERSONAS[this.currentPersona] || PERSONAS['koreassist'];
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

        escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }

        formatContent(content) {
            // Escape first (prevent XSS from model/user content), then apply
            // a minimal, safe markdown subset.
            return this.escapeHtml(String(content))
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/`([^`]+)`/g, '<code>$1</code>')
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
            // Real backend: POST /api/v1/agent/chat. No fabricated replies — on a
            // missing/failed backend the widget returns an honest status message.
            const persona = PERSONAS[this.currentPersona] || PERSONAS['koreassist'];
            const correlationId = this.uuid();
            const history = this.conversationHistory
                .filter(m => m.role === 'user' || m.role === 'assistant')
                .slice(-10);
            let resp;
            try {
                resp = await fetch(`${API_BASE}/api/v1/agent/chat`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Accept': 'application/json',
                        'X-Correlation-Id': correlationId
                    },
                    body: JSON.stringify({
                        agentId: this.currentPersona,
                        agentName: persona.name,
                        model: this.currentModel,
                        message: message,
                        correlationId: correlationId,
                        history: history
                    }),
                    signal: AbortSignal.timeout(45000)
                });
            } catch (e) {
                return `⚠️ I could not reach the KoreNet AI service from this site. Please try again shortly.\n\n(correlationId: ${correlationId})`;
            }
            if (resp.status === 503) {
                return `The AI backend is not yet configured in this environment, so I can't generate a live reply here. Your message was received.\n\n(correlationId: ${correlationId})`;
            }
            if (!resp.ok) {
                return `⚠️ The AI service returned an error (HTTP ${resp.status}). Please try again.\n\n(correlationId: ${correlationId})`;
            }
            let data;
            try { data = await resp.json(); } catch (e) { data = {}; }
            return (data && data.reply)
                ? data.reply
                : `I received your message but got an empty reply. Please rephrase or try again.\n\n(correlationId: ${correlationId})`;
        }
    }

    function bootKoreChatWidget() {
        window.koreChatWidgetInstance = new KoreChatWidget();
        return window.koreChatWidgetInstance;
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', bootKoreChatWidget);
    } else {
        bootKoreChatWidget();
    }

    // Public helper for a top-bar "Ask Benjii" search box: opens the widget,
    // switches to the Benjii Prime persona, and sends the query through the same
    // real /api/v1/agent/chat backend the widget already uses (no fabricated path).
    window.koreAskBenjii = function (query) {
        const q = (query || '').trim();
        const inst = window.koreChatWidgetInstance || bootKoreChatWidget();
        if (!inst.isOpen) inst.toggleChat();
        const benjiiKey = PERSONAS['benjii-prime'] ? 'benjii-prime' : inst.currentPersona;
        inst.changePersona(benjiiKey);
        const sel = document.getElementById('widgetPersonaSelect');
        if (sel) sel.value = benjiiKey;
        if (!q) return;
        const input = document.getElementById('widgetInput');
        if (input) input.value = q;
        inst.sendMessage();
    };

    window.KoreChatWidget = KoreChatWidget;
})();
