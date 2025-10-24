#!/usr/bin/env python3
"""
KoreNet Customer Portal - Settlement Display
Simple Flask app to display settlement confirmations with orchestrator integration
"""
from flask import Flask, render_template_string, jsonify, request
import json
import os

ORCHESTRATOR_ENABLED = False
try:
    from orchestrator import (
        KoreNetOrchestrator, 
        TransactionContext, 
        PersonaType,
        orchestrate_portal_transaction,
        validate_portal_transaction
    )
    ORCHESTRATOR_ENABLED = True
except ImportError:
    pass

app = Flask(__name__)

SETTLEMENTS_DATA = {
    "settlements": [
        {
            "reference": "FINAL-ABSA-MARJORIE-20251022",
            "escrow_contract_id": "ESC-ABSA-MARJORIE-6ECD9265",
            "amount": 300000000.00,
            "currency": "ZAR",
            "beneficiary": "MARJORIE BINGHAM TRUST",
            "bank": "ABSA Bank Limited",
            "status": "SETTLED",
            "confirmation_code": "CONF-54C2501FAFEB",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x607e06a0cb9740588eeca9335d4f0296"
        },
        {
            "reference": "FINAL-ABSA-STRYDOM-20251022",
            "escrow_contract_id": "ESC-ABSA-STRYDOM-0D99A9C9",
            "amount": 2500000.00,
            "currency": "ZAR",
            "beneficiary": "DR LI STRYDOM",
            "bank": "ABSA Bank Limited",
            "status": "SETTLED",
            "confirmation_code": "CONF-E37B4070121A",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x1a2b3c4d5e6f7890abcdef1234567890"
        },
        {
            "reference": "FINAL-BOA-MEDIA-LAW-20251022",
            "escrow_contract_id": "ESC-BOA-0A6479EB",
            "amount": 10000000.00,
            "currency": "USD",
            "beneficiary": "BANK OF AMERICA MEDIA LAW GROUP IOLTA",
            "bank": "Bank of America",
            "status": "SETTLED",
            "confirmation_code": "CONF-75D978A418B2",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x2b3c4d5e6f7890abcdef12345678901a"
        },
        {
            "reference": "FINAL-JPM-20251022",
            "escrow_contract_id": "ESC-JPM-E0017BE3",
            "amount": 200000000.00,
            "currency": "USD",
            "beneficiary": "JPMORGAN CHASE BANK",
            "bank": "JPMorgan Chase Bank",
            "status": "SETTLED",
            "confirmation_code": "CONF-82539E10775A",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x3c4d5e6f7890abcdef12345678901a2b"
        },
        {
            "reference": "FINAL-BARCLAYS-SUISSE-20251022",
            "escrow_contract_id": "ESC-BARCLAYS-B1ED81D8",
            "amount": 5000000000.00,
            "currency": "USD",
            "beneficiary": "BARCLAYS SUISSE (oneandonlyf)",
            "bank": "Barclays Bank Suisse SA",
            "status": "SETTLED",
            "confirmation_code": "CONF-EB519AF3D47F",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x4d5e6f7890abcdef12345678901a2b3c"
        },
        {
            "reference": "FINAL-FIDELITY-BTC-20251022",
            "escrow_contract_id": "ESC-FIDELITY-CF2CB3C9",
            "amount": 2500.00000000,
            "currency": "BTC",
            "btc_equivalent_usd": 100000000.00,
            "beneficiary": "FIDELITY DIGITAL ASSETS LLC",
            "bank": "Fidelity Digital Assets",
            "status": "SETTLED",
            "confirmation_code": "CONF-2AD9298F1A07",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0xe458cffed9714112b7df0891a3d87e5a"
        }
    ]
}

HOME_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Customer Portal</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
            text-align: center;
        }
        .header h1 {
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        .header p {
            color: #666;
            font-size: 1.1em;
        }
        .settlements-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 20px;
        }
        .settlement-card {
            background: white;
            border-radius: 10px;
            padding: 25px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            transition: transform 0.3s, box-shadow 0.3s;
            cursor: pointer;
        }
        .settlement-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 30px rgba(0,0,0,0.2);
        }
        .settlement-status {
            display: inline-block;
            padding: 5px 15px;
            border-radius: 20px;
            background: #10b981;
            color: white;
            font-size: 0.9em;
            font-weight: bold;
            margin-bottom: 15px;
        }
        .settlement-amount {
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }
        .settlement-beneficiary {
            font-size: 1.2em;
            color: #333;
            margin: 10px 0;
            font-weight: 600;
        }
        .settlement-bank {
            color: #666;
            margin: 5px 0;
        }
        .settlement-details {
            margin-top: 15px;
            padding-top: 15px;
            border-top: 1px solid #eee;
        }
        .detail-row {
            display: flex;
            justify-content: space-between;
            margin: 8px 0;
            font-size: 0.9em;
        }
        .detail-label {
            color: #666;
            font-weight: 600;
        }
        .detail-value {
            color: #333;
            font-family: monospace;
        }
        .view-button {
            display: block;
            width: 100%;
            padding: 12px;
            margin-top: 15px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            font-size: 1em;
            font-weight: bold;
            cursor: pointer;
            text-decoration: none;
            text-align: center;
            transition: background 0.3s;
        }
        .view-button:hover {
            background: #5568d3;
        }
        
        /* AI Chat Styles */
        .chat-toggle {
            position: fixed;
            top: 20px;
            right: 20px;
            background: rgba(255,255,255,0.9);
            border: none;
            color: #667eea;
            padding: 12px 20px;
            border-radius: 8px;
            cursor: pointer;
            box-shadow: 0 5px 15px rgba(0,0,0,0.2);
            font-size: 1.1em;
            font-weight: bold;
            z-index: 999;
        }
        .chat-toggle:hover {
            background: white;
            box-shadow: 0 8px 20px rgba(0,0,0,0.3);
        }
        
        .chat-sidebar {
            position: fixed;
            right: -400px;
            top: 0;
            width: 400px;
            height: 100vh;
            background: white;
            box-shadow: -5px 0 15px rgba(0,0,0,0.3);
            transition: right 0.3s ease;
            z-index: 1000;
            display: flex;
            flex-direction: column;
        }
        .chat-sidebar.open {
            right: 0;
        }
        .chat-header {
            background: #667eea;
            color: white;
            padding: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .chat-close {
            background: none;
            border: none;
            color: white;
            font-size: 1.5em;
            cursor: pointer;
        }
        .personas-section {
            padding: 20px;
            border-bottom: 1px solid #eee;
            max-height: 300px;
            overflow-y: auto;
        }
        .personas-section h3 {
            color: #667eea;
            margin-bottom: 15px;
            font-size: 1.1em;
        }
        .persona-item {
            display: flex;
            align-items: center;
            padding: 10px;
            margin-bottom: 8px;
            background: #f8f9fa;
            border-radius: 8px;
            cursor: pointer;
            transition: background 0.2s ease;
        }
        .persona-item:hover {
            background: #e9ecef;
        }
        .persona-item.active {
            background: #d1ecf1;
            border: 2px solid #17a2b8;
        }
        .persona-avatar {
            width: 35px;
            height: 35px;
            border-radius: 50%;
            margin-right: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.2em;
        }
        .persona-info {
            flex: 1;
        }
        .persona-name {
            font-weight: bold;
            font-size: 0.9em;
            color: #333;
        }
        .persona-role {
            font-size: 0.8em;
            color: #666;
        }
        .persona-status {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            margin-left: 5px;
        }
        .status-online { background: #28a745; }
        .status-busy { background: #ffc107; }
        .status-offline { background: #6c757d; }
        
        .chat-area {
            flex: 1;
            display: flex;
            flex-direction: column;
            padding: 20px;
        }
        .chat-messages {
            flex: 1;
            border: 1px solid #ddd;
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 15px;
            overflow-y: auto;
            max-height: 300px;
            background: #f8f9fa;
        }
        .message {
            margin-bottom: 15px;
            padding: 10px;
            border-radius: 8px;
        }
        .message.user {
            background: #e3f2fd;
            margin-left: 20px;
        }
        .message.ai {
            background: #f1f8e9;
            margin-right: 20px;
        }
        .message-header {
            font-weight: bold;
            font-size: 0.9em;
            margin-bottom: 5px;
        }
        .message-content {
            font-size: 0.9em;
            line-height: 1.4;
        }
        .chat-input-area {
            display: flex;
            gap: 10px;
        }
        .chat-input {
            flex: 1;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 8px;
            font-size: 0.9em;
        }
        .chat-send {
            padding: 10px 15px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
        }
        .chat-send:hover {
            background: #5568d3;
        }
    </style>
</head>
<body>
    <button class="chat-toggle" onclick="toggleChat()">💬 AI Chat</button>
    
    <div class="container">
        <div class="header">
            <h1>🏦 KoreNet Customer Portal</h1>
            <p>Settlement Confirmations & Transaction Details</p>
        </div>
        
        <div class="settlements-grid">
            {% for settlement in settlements %}
            <div class="settlement-card" onclick="window.location.href='/settlement/{{ settlement.reference }}'">
                <span class="settlement-status">{{ settlement.status }}</span>
                <div class="settlement-amount">
                    {% if settlement.currency == 'BTC' %}
                        {{ "%.8f"|format(settlement.amount) }} {{ settlement.currency }}
                        <div style="font-size: 0.5em; color: #666;">≈ ${{ "{:,.2f}".format(settlement.btc_equivalent_usd) }}</div>
                    {% else %}
                        {{ "{:,.2f}".format(settlement.amount) }} {{ settlement.currency }}
                    {% endif %}
                </div>
                <div class="settlement-beneficiary">{{ settlement.beneficiary }}</div>
                <div class="settlement-bank">{{ settlement.bank }}</div>
                
                <div class="settlement-details">
                    <div class="detail-row">
                        <span class="detail-label">Reference:</span>
                        <span class="detail-value">{{ settlement.reference[:20] }}...</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Escrow Contract:</span>
                        <span class="detail-value">{{ settlement.escrow_contract_id }}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Confirmation:</span>
                        <span class="detail-value">{{ settlement.confirmation_code }}</span>
                    </div>
                </div>
                
                <a href="/settlement/{{ settlement.reference }}" class="view-button">View Details</a>
            </div>
            {% endfor %}
        </div>
    </div>
    
    <!-- AI Chat Sidebar -->
    <div class="chat-sidebar" id="chatSidebar">
        <div class="chat-header">
            <h3>🤖 AI Assistants</h3>
            <button class="chat-close" onclick="toggleChat()">×</button>
        </div>
        
        <div class="personas-section">
            <h3>Available Personas</h3>
            <div class="persona-item active" data-persona="settlement-expert">
                <div class="persona-avatar" style="background: #28a745;">💰</div>
                <div class="persona-info">
                    <div class="persona-name">Settlement Expert</div>
                    <div class="persona-role">Payment Processing & Escrow</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="compliance-officer">
                <div class="persona-avatar" style="background: #dc3545;">📋</div>
                <div class="persona-info">
                    <div class="persona-name">Compliance Officer</div>
                    <div class="persona-role">AML/KYC & Regulatory</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="blockchain-analyst">
                <div class="persona-avatar" style="background: #6f42c1;">⛓️</div>
                <div class="persona-info">
                    <div class="persona-name">Blockchain Analyst</div>
                    <div class="persona-role">DLT & Smart Contracts</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="risk-manager">
                <div class="persona-avatar" style="background: #fd7e14;">⚠️</div>
                <div class="persona-info">
                    <div class="persona-name">Risk Manager</div>
                    <div class="persona-role">Risk Assessment & Mitigation</div>
                </div>
                <div class="persona-status status-busy"></div>
            </div>
            <div class="persona-item" data-persona="operations-lead">
                <div class="persona-avatar" style="background: #20c997;">🔧</div>
                <div class="persona-info">
                    <div class="persona-name">Operations Lead</div>
                    <div class="persona-role">System Operations & Support</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
            <div class="persona-item" data-persona="fraud-detective">
                <div class="persona-avatar" style="background: #e83e8c;">🕵️</div>
                <div class="persona-info">
                    <div class="persona-name">Fraud Detective</div>
                    <div class="persona-role">Fraud Detection & Investigation</div>
                </div>
                <div class="persona-status status-online"></div>
            </div>
        </div>
        
        <div class="chat-area">
            <div class="chat-messages" id="chatMessages">
                <div class="message ai">
                    <div class="message-header">Settlement Expert</div>
                    <div class="message-content">Hello! I'm here to help with settlement verification, escrow management, and payment processing. What transaction would you like me to analyze?</div>
                </div>
            </div>
            <div class="chat-input-area">
                <input type="text" class="chat-input" id="chatInput" placeholder="Ask about transactions, settlements, or compliance...">
                <button class="chat-send" onclick="sendMessage()">Send</button>
            </div>
        </div>
    </div>

    <script>
        let currentPersona = 'settlement-expert';
        let transactionContext = null;
        
        function toggleChat() {
            const sidebar = document.getElementById('chatSidebar');
            sidebar.classList.toggle('open');
        }
        
        function selectPersona(persona) {
            currentPersona = persona;
            document.querySelectorAll('.persona-item').forEach(item => {
                item.classList.remove('active');
            });
            document.querySelector(`[data-persona="${persona}"]`).classList.add('active');
            
            loadPersonaContext(persona);
        }
        
        function loadPersonaContext(persona) {
            const personas = {
                'settlement-expert': {
                    name: 'Settlement Expert',
                    greeting: 'I specialize in payment processing, settlement verification, and escrow management. How can I help with your transaction?'
                },
                'compliance-officer': {
                    name: 'Compliance Officer', 
                    greeting: 'I handle AML/KYC compliance, regulatory requirements, and sanctions screening. What compliance matter can I assist with?'
                },
                'blockchain-analyst': {
                    name: 'Blockchain Analyst',
                    greeting: 'I analyze blockchain transactions, smart contracts, and DLT operations. Which blockchain transaction needs review?'
                },
                'risk-manager': {
                    name: 'Risk Manager',
                    greeting: 'I assess transaction risks, fraud patterns, and mitigation strategies. What risk assessment do you need?'
                },
                'operations-lead': {
                    name: 'Operations Lead',
                    greeting: 'I manage system operations, troubleshooting, and technical support. How can I help resolve any issues?'
                },
                'fraud-detective': {
                    name: 'Fraud Detective',
                    greeting: 'I investigate suspicious activities, fraud patterns, and security threats. What transaction needs investigation?'
                }
            };
            
            const personaData = personas[persona];
            addMessage(personaData.greeting, 'ai', personaData.name);
        }
        
        function addMessage(content, type, sender = null, id = null) {
            const messagesDiv = document.getElementById('chatMessages');
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${type}`;
            if (id) messageDiv.id = id;
            
            const headerDiv = document.createElement('div');
            headerDiv.className = 'message-header';
            headerDiv.textContent = sender || (type === 'user' ? 'You' : 'AI Assistant');
            
            const contentDiv = document.createElement('div');
            contentDiv.className = 'message-content';
            contentDiv.textContent = content;
            
            messageDiv.appendChild(headerDiv);
            messageDiv.appendChild(contentDiv);
            messagesDiv.appendChild(messageDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
        
        async function sendMessage() {
            const input = document.getElementById('chatInput');
            const message = input.value.trim();
            if (!message) return;
            
            addMessage(message, 'user');
            input.value = '';
            
            // Call real AI API endpoint with orchestrator integration
            try {
                const personaName = document.querySelector(`[data-persona="${currentPersona}"] .persona-name`).textContent;
                
                // Show typing indicator
                const typingId = 'typing-' + Date.now();
                addMessage('Analyzing with AI...', 'ai', personaName, typingId);
                
                const response = await fetch(`/api/ai/persona/${currentPersona}`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        message: message,
                        reference: transactionContext?.reference || '',
                        amount: transactionContext?.amount || 0,
                        currency: transactionContext?.currency || 'USD',
                        status: transactionContext?.status || 'PENDING',
                        koreid: transactionContext?.koreid || '',
                        blockchain_anchor: transactionContext?.blockchain_anchor || null,
                        escrow_contract: transactionContext?.escrow_contract || null
                    })
                });
                
                // Remove typing indicator
                const typingMsg = document.getElementById(typingId);
                if (typingMsg) typingMsg.remove();
                
                const data = await response.json();
                
                if (data.success) {
                    // Add main AI response
                    addMessage(data.message, 'ai', personaName);
                    
                    // Add predictions if available
                    if (data.predictions && data.predictions.length > 0) {
                        addMessage('📊 Predictions: ' + data.predictions.join(', '), 'ai', personaName);
                    }
                    
                    // Add recommendations if available
                    if (data.recommendations && data.recommendations.length > 0) {
                        addMessage('💡 Recommendations: ' + data.recommendations.join(', '), 'ai', personaName);
                    }
                    
                    // Add risk score if available
                    if (data.risk_score !== undefined) {
                        const riskLevel = data.risk_score < 0.3 ? 'LOW' : data.risk_score < 0.7 ? 'MEDIUM' : 'HIGH';
                        const riskEmoji = data.risk_score < 0.3 ? '✅' : data.risk_score < 0.7 ? '⚠️' : '🚨';
                        addMessage(`${riskEmoji} Risk Score: ${(data.risk_score * 100).toFixed(1)}% (${riskLevel})`, 'ai', personaName);
                    }
                    
                    // Add confidence score
                    if (data.confidence !== undefined) {
                        addMessage(`🎯 Confidence: ${(data.confidence * 100).toFixed(1)}%`, 'ai', personaName);
                    }
                } else {
                    addMessage('Sorry, I encountered an error: ' + (data.error || 'Unknown error'), 'ai', 'System');
                }
            } catch (error) {
                console.error('AI API Error:', error);
                addMessage('Sorry, the AI service is temporarily unavailable. Please try again later.', 'ai', 'System');
            }
        }
        
        // Add event listeners for persona selection
        document.addEventListener('DOMContentLoaded', function() {
            document.querySelectorAll('.persona-item').forEach(item => {
                item.addEventListener('click', function() {
                    const persona = this.getAttribute('data-persona');
                    selectPersona(persona);
                });
            });
            
            // Enter key to send message
            document.getElementById('chatInput').addEventListener('keypress', function(e) {
                if (e.key === 'Enter') {
                    sendMessage();
                }
            });
        });
    </script>
</body>
</html>
"""

SETTLEMENT_DETAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Settlement Details - {{ settlement.reference }}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
        }
        .back-button {
            display: inline-block;
            padding: 10px 20px;
            background: white;
            color: #667eea;
            text-decoration: none;
            border-radius: 5px;
            margin-bottom: 20px;
            font-weight: bold;
        }
        .back-button:hover {
            background: #f0f0f0;
        }
        .detail-card {
            background: white;
            border-radius: 10px;
            padding: 40px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        .status-badge {
            display: inline-block;
            padding: 8px 20px;
            border-radius: 25px;
            background: #10b981;
            color: white;
            font-weight: bold;
            margin-bottom: 20px;
        }
        h1 {
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        .amount-display {
            font-size: 3em;
            font-weight: bold;
            color: #667eea;
            margin: 20px 0;
        }
        .section {
            margin: 30px 0;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 8px;
        }
        .section-title {
            font-size: 1.3em;
            color: #333;
            margin-bottom: 15px;
            font-weight: bold;
        }
        .info-row {
            display: flex;
            justify-content: space-between;
            padding: 12px 0;
            border-bottom: 1px solid #e0e0e0;
        }
        .info-row:last-child {
            border-bottom: none;
        }
        .info-label {
            color: #666;
            font-weight: 600;
        }
        .info-value {
            color: #333;
            font-family: monospace;
            text-align: right;
        }
        .blockchain-link {
            color: #667eea;
            text-decoration: none;
            word-break: break-all;
        }
        .blockchain-link:hover {
            text-decoration: underline;
        }
    </style>
</head>
<body>
    <div class="container">
        <a href="/" class="back-button">← Back to All Settlements</a>
        
        <div class="detail-card">
            <span class="status-badge">{{ settlement.status }}</span>
            <h1>Settlement Details</h1>
            
            <div class="amount-display">
                {% if settlement.currency == 'BTC' %}
                    {{ "%.8f"|format(settlement.amount) }} {{ settlement.currency }}
                    <div style="font-size: 0.4em; color: #666;">≈ ${{ "{:,.2f}".format(settlement.btc_equivalent_usd) }}</div>
                {% else %}
                    {{ "{:,.2f}".format(settlement.amount) }} {{ settlement.currency }}
                {% endif %}
            </div>
            
            <div class="section">
                <div class="section-title">Beneficiary Information</div>
                <div class="info-row">
                    <span class="info-label">Beneficiary:</span>
                    <span class="info-value">{{ settlement.beneficiary }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Bank:</span>
                    <span class="info-value">{{ settlement.bank }}</span>
                </div>
            </div>
            
            <div class="section">
                <div class="section-title">Transaction Details</div>
                <div class="info-row">
                    <span class="info-label">Reference:</span>
                    <span class="info-value">{{ settlement.reference }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Escrow Contract:</span>
                    <span class="info-value">{{ settlement.escrow_contract_id }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Confirmation Code:</span>
                    <span class="info-value">{{ settlement.confirmation_code }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Settlement Time:</span>
                    <span class="info-value">{{ settlement.settlement_time }}</span>
                </div>
            </div>
            
            <div class="section">
                <div class="section-title">Blockchain Verification</div>
                <div class="info-row">
                    <span class="info-label">Blockchain Anchor:</span>
                    <span class="info-value">
                        <a href="https://verify.korenet.cloud/tx/{{ settlement.blockchain_anchor }}" 
                           class="blockchain-link" target="_blank">
                            {{ settlement.blockchain_anchor }}
                        </a>
                    </span>
                </div>
                <div class="info-row">
                    <span class="info-label">Verification URL:</span>
                    <span class="info-value">
                        <a href="https://verify.korenet.cloud/settlement/{{ settlement.reference }}" 
                           class="blockchain-link" target="_blank">
                            Verify on KoreChain
                        </a>
                    </span>
                </div>
            </div>
        </div>
    </div>
</body>
</html>
"""

@app.route('/')
def home():
    """Display all settlements"""
    return render_template_string(HOME_TEMPLATE, settlements=SETTLEMENTS_DATA['settlements'])

@app.route('/settlement/<reference>')
def settlement_detail(reference):
    """Display individual settlement details"""
    settlement = next((s for s in SETTLEMENTS_DATA['settlements'] if s['reference'] == reference), None)
    if not settlement:
        return "Settlement not found", 404
    return render_template_string(SETTLEMENT_DETAIL_TEMPLATE, settlement=settlement)

@app.route('/api/settlements')
def api_settlements():
    """API endpoint for settlements data"""
    return jsonify(SETTLEMENTS_DATA)

@app.route('/api/settlement/<reference>')
def api_settlement_detail(reference):
    """API endpoint for individual settlement"""
    settlement = next((s for s in SETTLEMENTS_DATA['settlements'] if s['reference'] == reference), None)
    if not settlement:
        return jsonify({"error": "Settlement not found"}), 404
    return jsonify(settlement)

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "service": "customer-portal"})

@app.route('/ready')
def ready():
    """Readiness probe endpoint"""
    return jsonify({"status": "ready", "settlements_count": len(SETTLEMENTS_DATA['settlements'])})

@app.route('/api/orchestrate/transaction', methods=['POST'])
def orchestrate_transaction():
    """Orchestrate E2E transaction with cross-module integration"""
    if not ORCHESTRATOR_ENABLED:
        return jsonify({
            "success": False,
            "error": "Orchestrator module not available"
        }), 503
    
    try:
        data = request.json
        result = orchestrate_portal_transaction(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/orchestrate/validate', methods=['POST'])
def orchestrate_validate():
    """Validate transaction across all modules"""
    if not ORCHESTRATOR_ENABLED:
        return jsonify({
            "success": False,
            "error": "Orchestrator module not available"
        }), 503
    
    try:
        data = request.json
        result = validate_portal_transaction(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/ai/persona/<persona>', methods=['POST'])
def get_persona_insights(persona):
    """Get AI insights from specific persona"""
    if not ORCHESTRATOR_ENABLED:
        return jsonify({
            "success": False,
            "error": "Orchestrator module not available"
        }), 503
    
    try:
        from orchestrator import KoreNetOrchestrator, TransactionContext, PersonaType
        
        data = request.json
        context = TransactionContext(
            reference=data.get("reference", ""),
            amount=data.get("amount", 0.0),
            currency=data.get("currency", "USD"),
            status=data.get("status", "PENDING"),
            koreid=data.get("koreid", ""),
            blockchain_anchor=data.get("blockchain_anchor"),
            escrow_contract=data.get("escrow_contract")
        )
        
        orchestrator = KoreNetOrchestrator()
        persona_type = PersonaType(persona)
        insight = orchestrator.get_ai_insights(context, persona_type)
        
        return jsonify({
            "success": True,
            "persona": insight.persona.value,
            "message": insight.message,
            "confidence": insight.confidence,
            "predictions": insight.predictions,
            "recommendations": insight.recommendations,
            "risk_score": insight.risk_score,
            "timestamp": insight.timestamp
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
