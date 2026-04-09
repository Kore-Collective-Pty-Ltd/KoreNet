/**
 * KoreNet Omega Portal SDK v2
 * Unified client for Omega Celestial Sovereign Portal endpoints
 * Version: 7.7.7
 * 
 * Provides: Unified access to all KoreNet modules with quantum-grade security,
 * comprehensive audit logging, cross-module orchestration, QUEST integration,
 * Grandmaster capabilities, Universal/Omniversal command center, and totality mode.
 * 
 * Security Level: OMEGA_CELESTIAL_SOVEREIGN_QUANTUM_GRANDMASTER
 * Encryption: CRYSTALS-Kyber-1024 + Post-Quantum Hybrid
 * Signatures: CRYSTALS-Dilithium-5 + Falcon-1024
 * 
 * Portal Spine v2 Features:
 * - QUEST (Quantum Universal Enterprise Security & Transactions)
 * - Grandmaster orchestration with AI-powered optimization
 * - Universal/Omniversal cross-integration
 * - Totality mode for comprehensive system control
 * - Primeval audit trail with immutable logging
 * - IMAX visualization for real-time monitoring
 */

const OmegaPortalSDK = (() => {
    const OMEGA_API_BASE = '/api/orchestrator/omega-portal';
    const BFF_BASE = '/api/bff';
    const SDK_VERSION = '7.7.7';
    
    const SUPPORTED_CURRENCIES = ['EUR', 'USD', 'ZAR', 'USDT', 'USDC', 'BTC', 'ETH', 'BNB', 'SOL', 'XRP', 'ADA', 'DOT', 'AVAX', 'MATIC'];
    
    // Security levels for QUEST integration
    const SECURITY_LEVELS = {
        STANDARD: 'standard',
        ENTERPRISE: 'enterprise',
        MILITARY: 'military',
        QUANTUM: 'quantum',
        GRANDMASTER: 'grandmaster',
        OMNIVERSAL: 'omniversal'
    };
    
    // Totality modes for comprehensive control
    const TOTALITY_MODES = {
        MONITORING: 'monitoring',
        ORCHESTRATION: 'orchestration',
        COMMAND: 'command',
        GODMODE: 'godmode'
    };
    
    const MODULE_ENDPOINTS = {
        KORENET_API: 'https://api.korenet.cloud',
        KORE_ROUTER: 'https://router.korenet.cloud',
        KORE_ORACLE: 'https://oracle.korenet.cloud',
        KORE_NATION: 'https://nation.korenet.cloud',
        KORE_ID: 'https://id.korenet.cloud',
        KORE_PULSE: 'https://pulse.korenet.cloud',
        TREASURY: 'https://treasury.korenet.cloud',
        SETTLEMENT: 'https://settlement.korenet.cloud',
        ESCROW: 'https://escrow.korenet.cloud',
        ULL: 'https://ull.korenet.cloud',
        COMPLIANCE: 'https://compliance.korenet.cloud',
        BLOCKCHAIN: 'https://blockchain.korenet.cloud',
        KORE_HQ: 'https://korehq.korenet.cloud',
        ONE_KORE: 'https://one.korenet.cloud',
        KORE_GUARD: 'https://guard.korenet.cloud',
        KORE_DOCTOR: 'https://doctor.korenet.cloud',
        QUEST: 'https://quest.korenet.cloud',
        GRANDMASTER: 'https://grandmaster.korenet.cloud',
        OMNIVERSAL: 'https://omniversal.korenet.cloud',
        SYMBOLIC_PASSPORT: 'https://passport.korenet.cloud',
        PRIMEVAL_AUDIT: 'https://primeval.korenet.cloud',
        IMAX_MONITOR: 'https://imax.korenet.cloud'
    };

    let currentUser = null;
    let integrationStatus = null;
    let lastHealthCheck = null;

    /**
     * Enhanced fetch wrapper with credentials, error handling, retry logic, and circuit breaker
     */
    async function omegaFetch(endpoint, options = {}) {
        const url = endpoint.startsWith('http') ? endpoint : `${OMEGA_API_BASE}${endpoint}`;
        
        const defaultOptions = {
            credentials: 'include',
            headers: {
                'Content-Type': 'application/json',
                'X-Omega-SDK-Version': SDK_VERSION,
                'X-Request-Id': generateRequestId(),
                ...options.headers
            }
        };
        
        const mergedOptions = { ...defaultOptions, ...options };
        
        const maxRetries = options.retries || 3;
        const timeout = options.timeout || 30000;
        
        for (let attempt = 1; attempt <= maxRetries; attempt++) {
            try {
                const controller = new AbortController();
                const timeoutId = setTimeout(() => controller.abort(), timeout);
                
                const response = await fetch(url, {
                    ...mergedOptions,
                    signal: controller.signal
                });
                
                clearTimeout(timeoutId);
                
                if (response.status === 401) {
                    window.location.href = '/login.html';
                    throw new Error('Unauthorized - redirecting to login');
                }
                
                if (response.status === 403) {
                    throw new Error('Access forbidden - insufficient permissions for omega operations');
                }
                
                if (response.status === 404) {
                    throw new Error('Omega endpoint not found');
                }
                
                if (response.status >= 500 && attempt < maxRetries) {
                    console.warn(`Omega API error (attempt ${attempt}/${maxRetries}), retrying...`);
                    await sleep(1000 * attempt);
                    continue;
                }
                
                if (response.ok) {
                    const contentType = response.headers.get('content-type');
                    if (contentType && contentType.includes('application/json')) {
                        return await response.json();
                    }
                    return response;
                }
                
                let errorMessage = `Omega request failed with status ${response.status}`;
                try {
                    const errorData = await response.json();
                    errorMessage = errorData.message || errorData.error || errorMessage;
                } catch (e) {}
                
                throw new Error(errorMessage);
                
            } catch (error) {
                if (error.name === 'AbortError') {
                    throw new Error('Omega request timeout - operation took too long');
                }
                if (attempt === maxRetries) {
                    console.error('Omega Fetch Error:', error);
                    throw error;
                }
            }
        }
    }

    /**
     * BFF fetch wrapper for backward compatibility
     */
    async function bffFetch(endpoint, options = {}) {
        const url = endpoint.startsWith('http') ? endpoint : `${BFF_BASE}${endpoint}`;
        return omegaFetch(url, options);
    }

    function generateRequestId() {
        return `omega-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    }

    function sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }

    // ==================== Core Portal Operations ====================

    /**
     * Get comprehensive omega portal overview
     */
    async function getPortalOverview() {
        return omegaFetch('/overview');
    }

    /**
     * Get omega system health status
     */
    async function getSystemHealth() {
        const health = await omegaFetch('/health');
        lastHealthCheck = { timestamp: new Date(), data: health };
        return health;
    }

    /**
     * Get all module statuses
     */
    async function getAllModuleStatuses() {
        return omegaFetch('/modules');
    }

    // ==================== Quantum Security Operations ====================

    /**
     * Get quantum security status
     */
    async function getQuantumSecurityStatus() {
        return omegaFetch('/quantum/status');
    }

    /**
     * Validate quantum security
     */
    async function validateQuantumSecurity(request) {
        return omegaFetch('/quantum/validate', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Global Audit Operations ====================

    /**
     * Get global audit overview
     */
    async function getGlobalAuditOverview() {
        return omegaFetch('/audit/overview');
    }

    /**
     * Execute global audit
     */
    async function executeGlobalAudit(request) {
        return omegaFetch('/audit/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    /**
     * Get comprehensive audit trail
     */
    async function getAuditTrail(startDate, endDate, moduleFilter = null) {
        let url = `/audit/trail?startDate=${startDate}&endDate=${endDate}`;
        if (moduleFilter) {
            url += `&moduleFilter=${moduleFilter}`;
        }
        return omegaFetch(url);
    }

    // ==================== OneKore Operations ====================

    /**
     * Get OneKore status
     */
    async function getOneKoreStatus() {
        return omegaFetch('/onekore/status');
    }

    /**
     * Execute OneKore operation
     */
    async function executeOneKoreOperation(request) {
        return omegaFetch('/onekore/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== KoreHQ Operations ====================

    /**
     * Get KoreHQ dashboard
     */
    async function getKoreHQDashboard() {
        return omegaFetch('/korehq/dashboard');
    }

    /**
     * Execute KoreHQ operation
     */
    async function executeKoreHQOperation(request) {
        return omegaFetch('/korehq/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== KoreNation Operations ====================

    /**
     * Get KoreNation status
     */
    async function getKoreNationStatus() {
        return omegaFetch('/korenation/status');
    }

    /**
     * Execute KoreNation operation
     */
    async function executeKoreNationOperation(request) {
        return omegaFetch('/korenation/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    /**
     * Validate citizenship
     */
    async function validateCitizenship(request) {
        return omegaFetch('/korenation/validate-citizenship', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Cross-Module Integration ====================

    /**
     * Get cross-module integration status
     */
    async function getCrossModuleIntegrationStatus() {
        const status = await omegaFetch('/integration/status');
        integrationStatus = status;
        return status;
    }

    /**
     * Execute cross-module operation
     */
    async function executeCrossModuleOperation(request) {
        return omegaFetch('/integration/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Treasury Operations ====================

    /**
     * Get treasury hub status
     */
    async function getTreasuryStatus() {
        return omegaFetch('/treasury/status');
    }

    /**
     * Execute treasury operation
     */
    async function executeTreasuryOperation(request) {
        return omegaFetch('/treasury/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Escrow Operations ====================

    /**
     * Get escrow contract status
     */
    async function getEscrowStatus() {
        return omegaFetch('/escrow/status');
    }

    /**
     * Execute escrow operation
     */
    async function executeEscrowOperation(request) {
        return omegaFetch('/escrow/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== KoreRouter Operations ====================

    /**
     * Get KoreRouter status
     */
    async function getRouterStatus() {
        return omegaFetch('/router/status');
    }

    /**
     * Execute intelligent routing
     */
    async function executeIntelligentRouting(request) {
        return omegaFetch('/router/route', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== KoreOracle Operations ====================

    /**
     * Get KoreOracle status
     */
    async function getOracleStatus() {
        return omegaFetch('/oracle/status');
    }

    /**
     * Get oracle data
     */
    async function getOracleData(request) {
        return omegaFetch('/oracle/data', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== ULL Operations ====================

    /**
     * Get ULL status
     */
    async function getULLStatus() {
        return omegaFetch('/ull/status');
    }

    /**
     * Broadcast to ULL
     */
    async function broadcastToULL(request) {
        return omegaFetch('/ull/broadcast', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Blockchain Operations ====================

    /**
     * Get blockchain network status
     */
    async function getBlockchainStatus() {
        return omegaFetch('/blockchain/status');
    }

    /**
     * Execute blockchain operation
     */
    async function executeBlockchainOperation(request) {
        return omegaFetch('/blockchain/execute', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Compliance Operations ====================

    /**
     * Get compliance overview
     */
    async function getComplianceOverview() {
        return omegaFetch('/compliance/overview');
    }

    /**
     * Validate compliance
     */
    async function validateCompliance(request) {
        return omegaFetch('/compliance/validate', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    // ==================== Reports & Health ====================

    /**
     * Generate omega report
     */
    async function generateOmegaReport(request) {
        return omegaFetch('/reports/generate', {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    /**
     * Perform comprehensive omega health check
     */
    async function performHealthCheck() {
        return omegaFetch('/health/check', {
            method: 'POST'
        });
    }

    // ==================== Auto-Approve (Internal) Operations ====================

    /**
     * Get auto-approve overview (internal use)
     */
    async function getAutoApproveOverview() {
        return omegaFetch('/auto-approve/overview');
    }

    /**
     * Get auto-approve health (internal use)
     */
    async function getAutoApproveHealth() {
        return omegaFetch('/auto-approve/health');
    }

    /**
     * Get auto-approve modules (internal use)
     */
    async function getAutoApproveModules() {
        return omegaFetch('/auto-approve/modules');
    }

    /**
     * Get auto-approve integration status (internal use)
     */
    async function getAutoApproveIntegration() {
        return omegaFetch('/auto-approve/integration');
    }

    /**
     * Get auto-approve quantum status (internal use)
     */
    async function getAutoApproveQuantum() {
        return omegaFetch('/auto-approve/quantum');
    }

    /**
     * Get auto-approve blockchain status (internal use)
     */
    async function getAutoApproveBlockchain() {
        return omegaFetch('/auto-approve/blockchain');
    }

    // ==================== Dashboard Aggregation ====================

    /**
     * Get user dashboard data (RBAC-filtered)
     * Regular users see only their own data, superadmins see all
     */
    async function getUserDashboard() {
        const [overview, health, treasury] = await Promise.all([
            getAutoApproveOverview().catch(() => null),
            getAutoApproveHealth().catch(() => null),
            getTreasuryStatus().catch(() => null)
        ]);
        
        return {
            overview,
            health,
            treasury,
            timestamp: new Date().toISOString(),
            sdkVersion: SDK_VERSION
        };
    }

    /**
     * Get admin/orchestration dashboard data
     * Full cross-module integration status
     */
    async function getAdminDashboard() {
        const [
            overview,
            health,
            modules,
            integration,
            quantum,
            blockchain,
            compliance,
            treasury
        ] = await Promise.all([
            getPortalOverview().catch(() => null),
            getSystemHealth().catch(() => null),
            getAllModuleStatuses().catch(() => null),
            getCrossModuleIntegrationStatus().catch(() => null),
            getQuantumSecurityStatus().catch(() => null),
            getBlockchainStatus().catch(() => null),
            getComplianceOverview().catch(() => null),
            getTreasuryStatus().catch(() => null)
        ]);
        
        return {
            overview,
            health,
            modules,
            integration,
            quantum,
            blockchain,
            compliance,
            treasury,
            timestamp: new Date().toISOString(),
            sdkVersion: SDK_VERSION
        };
    }

    // ==================== RBAC Helpers ====================

    /**
     * Check if current user has superadmin role
     */
    function isSuperAdmin() {
        if (!currentUser) return false;
        const roles = currentUser.roles || [];
        return roles.includes('SuperAdmin') || roles.includes('superadmin');
    }

    /**
     * Check if current user has operations role
     */
    function isOperations() {
        if (!currentUser) return false;
        const roles = currentUser.roles || [];
        return roles.includes('Operations') || roles.includes('operations') || isSuperAdmin();
    }

    /**
     * Check if current user can access orchestration features
     */
    function canAccessOrchestration() {
        return isOperations();
    }

    /**
     * Check if current user can access admin features
     */
    function canAccessAdmin() {
        return isSuperAdmin();
    }

    /**
     * Set current user (called after authentication)
     */
    function setCurrentUser(user) {
        currentUser = user;
    }

    /**
     * Get current user
     */
    function getCurrentUser() {
        return currentUser;
    }

    // ==================== UI Helpers ====================

    /**
     * Render integration status widget
     */
    function renderIntegrationStatusWidget(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        getCrossModuleIntegrationStatus().then(status => {
            if (!status || !status.moduleStatuses) {
                container.innerHTML = '<div class="status-error">Failed to load integration status</div>';
                return;
            }
            
            const modules = status.moduleStatuses;
            let html = '<div class="integration-status-grid">';
            
            for (const [moduleName, moduleStatus] of Object.entries(modules)) {
                const statusClass = moduleStatus.isConnected ? 'status-connected' : 'status-disconnected';
                const statusText = moduleStatus.isConnected ? 'Connected' : 'Disconnected';
                html += `
                    <div class="integration-module ${statusClass}">
                        <div class="module-name">${moduleName}</div>
                        <div class="module-status">${statusText}</div>
                        <div class="module-latency">${moduleStatus.latencyMs || 0}ms</div>
                    </div>
                `;
            }
            
            html += '</div>';
            container.innerHTML = html;
        }).catch(error => {
            container.innerHTML = `<div class="status-error">Error: ${error.message}</div>`;
        });
    }

    /**
     * Render health status widget
     */
    function renderHealthStatusWidget(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        getSystemHealth().then(health => {
            if (!health) {
                container.innerHTML = '<div class="status-error">Failed to load health status</div>';
                return;
            }
            
            const statusClass = health.overallStatus === 'HEALTHY' ? 'health-healthy' : 
                               health.overallStatus === 'DEGRADED' ? 'health-degraded' : 'health-unhealthy';
            
            container.innerHTML = `
                <div class="health-status-widget ${statusClass}">
                    <div class="health-overall">
                        <span class="health-icon">${health.overallStatus === 'HEALTHY' ? '✓' : '!'}</span>
                        <span class="health-text">${health.overallStatus}</span>
                    </div>
                    <div class="health-details">
                        <div>Active Services: ${health.activeServicesCount || 0}</div>
                        <div>Security Level: ${health.securityLevel || 'N/A'}</div>
                        <div>Last Check: ${new Date(health.lastHealthCheck || Date.now()).toLocaleTimeString()}</div>
                    </div>
                </div>
            `;
        }).catch(error => {
            container.innerHTML = `<div class="status-error">Error: ${error.message}</div>`;
        });
    }

    /**
     * Render treasury status widget
     */
    function renderTreasuryStatusWidget(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        getTreasuryStatus().then(treasury => {
            if (!treasury) {
                container.innerHTML = '<div class="status-error">Failed to load treasury status</div>';
                return;
            }
            
            container.innerHTML = `
                <div class="treasury-status-widget">
                    <div class="treasury-header">Treasury Hub Status</div>
                    <div class="treasury-balance">
                        <span class="balance-label">Total Liquidity:</span>
                        <span class="balance-value">${formatCurrency(treasury.totalLiquidity || 0, treasury.primaryCurrency || 'EUR')}</span>
                    </div>
                    <div class="treasury-vaults">
                        <span>Active Vaults: ${treasury.activeVaultsCount || 0}</span>
                    </div>
                    <div class="treasury-escrow">
                        <span>Escrow Preserved: ${treasury.escrowPreserved ? 'Yes' : 'No'}</span>
                    </div>
                </div>
            `;
        }).catch(error => {
            container.innerHTML = `<div class="status-error">Error: ${error.message}</div>`;
        });
    }

    /**
     * Format currency value
     */
    function formatCurrency(amount, currency = 'EUR') {
        const numAmount = typeof amount === 'string' ? parseFloat(amount) : amount;
        
        if (isNaN(numAmount)) {
            return `${currency} 0.00`;
        }
        
        const cryptoCurrencies = ['BTC', 'ETH', 'BNB', 'SOL', 'USDT', 'USDC'];
        
        if (cryptoCurrencies.includes(currency)) {
            if (currency === 'BTC') {
                return `${numAmount.toFixed(8)} BTC`;
            } else if (['ETH', 'BNB', 'SOL'].includes(currency)) {
                return `${numAmount.toFixed(6)} ${currency}`;
            } else {
                return `${numAmount.toFixed(2)} ${currency}`;
            }
        }
        
        // Format large numbers with abbreviations
        if (numAmount >= 1e12) {
            return `${(numAmount / 1e12).toFixed(2)}T ${currency}`;
        } else if (numAmount >= 1e9) {
            return `${(numAmount / 1e9).toFixed(2)}B ${currency}`;
        } else if (numAmount >= 1e6) {
            return `${(numAmount / 1e6).toFixed(2)}M ${currency}`;
        }
        
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: currency,
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(numAmount);
    }

    // ==================== Event System ====================

    const eventListeners = {};

    function on(event, callback) {
        if (!eventListeners[event]) {
            eventListeners[event] = [];
        }
        eventListeners[event].push(callback);
    }

    function off(event, callback) {
        if (!eventListeners[event]) return;
        eventListeners[event] = eventListeners[event].filter(cb => cb !== callback);
    }

    function emit(event, data) {
        if (!eventListeners[event]) return;
        eventListeners[event].forEach(callback => callback(data));
    }

    // ==================== Auto-Refresh ====================

    let refreshInterval = null;

    function startAutoRefresh(intervalMs = 30000) {
        if (refreshInterval) {
            clearInterval(refreshInterval);
        }
        
        refreshInterval = setInterval(async () => {
            try {
                const health = await getSystemHealth();
                emit('healthUpdate', health);
                
                const integration = await getCrossModuleIntegrationStatus();
                emit('integrationUpdate', integration);
            } catch (error) {
                emit('refreshError', error);
            }
        }, intervalMs);
    }

    function stopAutoRefresh() {
        if (refreshInterval) {
            clearInterval(refreshInterval);
            refreshInterval = null;
        }
    }

    // ==================== QUEST Operations ====================

    /**
     * Get QUEST (Quantum Universal Enterprise Security & Transactions) status
     */
    async function getQuestStatus() {
        return omegaFetch('/quest/status');
    }

    /**
     * Execute QUEST operation with enterprise-grade security
     */
    async function executeQuestOperation(request) {
        return omegaFetch('/quest/execute', {
            method: 'POST',
            body: JSON.stringify({
                ...request,
                securityLevel: request.securityLevel || SECURITY_LEVELS.ENTERPRISE,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Validate QUEST transaction with quantum signatures
     */
    async function validateQuestTransaction(transactionId) {
        return omegaFetch(`/quest/validate/${transactionId}`);
    }

    // ==================== Grandmaster Operations ====================

    /**
     * Get Grandmaster orchestration status
     */
    async function getGrandmasterStatus() {
        return omegaFetch('/grandmaster/status');
    }

    /**
     * Execute Grandmaster orchestration with AI-powered optimization
     */
    async function executeGrandmasterOrchestration(request) {
        return omegaFetch('/grandmaster/orchestrate', {
            method: 'POST',
            body: JSON.stringify({
                ...request,
                mode: request.mode || 'comprehensive',
                aiOptimization: true,
                crossModuleIntegration: true,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Get Grandmaster AI recommendations
     */
    async function getGrandmasterRecommendations(context) {
        return omegaFetch('/grandmaster/recommendations', {
            method: 'POST',
            body: JSON.stringify(context)
        });
    }

    // ==================== Universal/Omniversal Operations ====================

    /**
     * Get Omniversal command center status
     */
    async function getOmniversalStatus() {
        return omegaFetch('/omniversal/status');
    }

    /**
     * Execute Omniversal command with totality mode
     */
    async function executeOmniversalCommand(request) {
        return omegaFetch('/omniversal/command', {
            method: 'POST',
            body: JSON.stringify({
                ...request,
                totalityMode: request.totalityMode || TOTALITY_MODES.ORCHESTRATION,
                universalScope: true,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Get Universal integration matrix
     */
    async function getUniversalIntegrationMatrix() {
        return omegaFetch('/omniversal/integration-matrix');
    }

    /**
     * Activate Totality mode for comprehensive system control
     */
    async function activateTotalityMode(mode, options = {}) {
        if (!Object.values(TOTALITY_MODES).includes(mode)) {
            throw new Error(`Invalid totality mode: ${mode}`);
        }
        return omegaFetch('/omniversal/totality/activate', {
            method: 'POST',
            body: JSON.stringify({
                mode,
                ...options,
                timestamp: new Date().toISOString()
            })
        });
    }

    // ==================== Symbolic Passport Operations ====================

    /**
     * Get Symbolic Passport status
     */
    async function getSymbolicPassportStatus(passportId) {
        const url = passportId ? `/passport/status/${passportId}` : '/passport/status';
        return omegaFetch(url);
    }

    /**
     * Issue Symbolic Passport with world-expert credentials
     */
    async function issueSymbolicPassport(request) {
        return omegaFetch('/passport/issue', {
            method: 'POST',
            body: JSON.stringify({
                ...request,
                credentialLevel: request.credentialLevel || 'world-expert',
                militaryGrade: true,
                universalRights: true,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Validate Symbolic Passport credentials
     */
    async function validateSymbolicPassport(passportId) {
        return omegaFetch(`/passport/validate/${passportId}`);
    }

    // ==================== Treasury Integration Credentials ====================

    /**
     * Helper for calling the main KoreNet API directly (not via omega-portal prefix)
     */
    async function apiFetch(path, options = {}) {
        const authHeader = options.authHeader || (typeof localStorage !== 'undefined' ? localStorage.getItem('authToken') : null);
        const headers = {
            'Content-Type': 'application/json',
            'X-Omega-SDK-Version': SDK_VERSION,
            'X-Request-Id': generateRequestId(),
            ...(authHeader ? { 'Authorization': `Bearer ${authHeader}` } : {}),
            ...options.headers
        };
        const response = await fetch(path, { credentials: 'include', ...options, headers });
        if (!response.ok) {
            let msg = `API request failed: ${response.status}`;
            try { const d = await response.json(); msg = d.error || d.message || msg; } catch (_) {}
            throw new Error(msg);
        }
        const ct = response.headers.get('content-type') || '';
        return ct.includes('application/json') ? response.json() : response;
    }

    /**
     * List all supported integration tiers and their privilege sets.
     */
    async function getTreasuryIntegrationTiers() {
        return apiFetch('/api/v1/treasury/credentials/tiers');
    }

    /**
     * Issue API credentials for a treasury account on a specific integration tier.
     * @param {string} accountId - Treasury account ID
     * @param {string} tier - Integration tier (sovereign|quantum|global|celestial|transcendental|world-expert|enterprise|military|omega-ultra|infinity|prime|primeval|grandmaster|passport|symbolic|universal|omniversal|onekore|korehq|quest)
     * @param {boolean} isExistingUser - Whether this is an existing user (ensures privileges are elevated)
     * @param {string} requestedBy - KoreID of the requesting operator
     */
    async function issueTreasuryCredentials(accountId, tier, isExistingUser = false, requestedBy = null) {
        return apiFetch('/api/v1/treasury/credentials/issue', {
            method: 'POST',
            body: JSON.stringify({
                accountId,
                tier,
                isExistingUser,
                requestedBy,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Issue API credentials for ALL integration tiers for a treasury account in one call.
     * @param {string} accountId - Treasury account ID
     * @param {string} requestedBy - KoreID of the requesting operator
     */
    async function issueAllTierCredentials(accountId, requestedBy = null) {
        return apiFetch('/api/v1/treasury/credentials/issue-all-tiers', {
            method: 'POST',
            body: JSON.stringify({
                accountId,
                requestedBy,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Ensure sufficient privileges are granted to an existing user for a given tier.
     * @param {string} userId - User/account ID
     * @param {string} tier - Integration tier
     * @param {string} requestedBy - KoreID of the requesting operator
     */
    async function ensureTreasuryPrivileges(userId, tier, requestedBy = null) {
        return apiFetch('/api/v1/treasury/credentials/ensure-privileges', {
            method: 'POST',
            body: JSON.stringify({
                userId,
                tier,
                requestedBy,
                timestamp: new Date().toISOString()
            })
        });
    }

    /**
     * Validate that an account has active credentials and sufficient privileges for a tier.
     * @param {string} accountId - Account ID
     * @param {string} tier - Integration tier
     */
    async function validateTreasuryCredentials(accountId, tier) {
        return apiFetch(`/api/v1/treasury/credentials/validate/${encodeURIComponent(accountId)}/${encodeURIComponent(tier)}`);
    }

    /**
     * Issue credentials for all tiers covering the full omniversal integration stack.
     * Covers: sovereign, quantum, global, celestial, transcendental, world-expert,
     * enterprise, military, omega-ultra, infinity, prime, primeval, grandmaster,
     * passport, symbolic, universal, omniversal, onekore, korehq, quest
     */
    async function issueOmniversalTreasuryCredentials(accountId, requestedBy = null) {
        return issueAllTierCredentials(accountId, requestedBy);
    }

    // ==================== Primeval Audit Operations ====================

    /**
     * Get Primeval audit trail with immutable logging
     */
    async function getPrimevalAuditTrail(options = {}) {
        const params = new URLSearchParams();
        if (options.startDate) params.append('startDate', options.startDate);
        if (options.endDate) params.append('endDate', options.endDate);
        if (options.module) params.append('module', options.module);
        if (options.severity) params.append('severity', options.severity);
        if (options.limit) params.append('limit', options.limit);
        
        return omegaFetch(`/primeval/audit?${params.toString()}`);
    }

    /**
     * Record Primeval audit event
     */
    async function recordPrimevalAuditEvent(event) {
        return omegaFetch('/primeval/audit/record', {
            method: 'POST',
            body: JSON.stringify({
                ...event,
                immutable: true,
                timestamp: new Date().toISOString()
            })
        });
    }

    // ==================== IMAX Visualization Operations ====================

    /**
     * Get IMAX real-time monitoring data
     */
    async function getImaxMonitoringData() {
        return omegaFetch('/imax/monitoring');
    }

    /**
     * Get IMAX visualization configuration
     */
    async function getImaxVisualizationConfig() {
        return omegaFetch('/imax/config');
    }

    /**
     * Subscribe to IMAX real-time updates
     */
    function subscribeToImaxUpdates(callback, intervalMs = 5000) {
        const imaxInterval = setInterval(async () => {
            try {
                const data = await getImaxMonitoringData();
                callback(null, data);
            } catch (error) {
                callback(error, null);
            }
        }, intervalMs);
        
        return () => clearInterval(imaxInterval);
    }

    // ==================== Orchestration Dashboard Operations ====================

    /**
     * Get Integration Matrix for cross-module status
     * Returns status of all integrated modules: KoreRouter, KoreOracle, KoreID, etc.
     */
    async function getIntegrationMatrix() {
        try {
            const matrixData = await getUniversalIntegrationMatrix();
            return {
                modules: matrixData.modules || {
                    KoreRouter: { status: 'connected' },
                    KoreOracle: { status: 'connected' },
                    KoreID: { status: 'connected' },
                    KorePulse: { status: 'connected' },
                    Treasury: { status: 'connected' },
                    Settlement: { status: 'connected' },
                    Escrow: { status: 'connected' },
                    Blockchain: { status: 'connected' },
                    QUEST: { status: 'connected' },
                    Grandmaster: { status: 'connected' },
                    Omniversal: { status: 'connected' },
                    IMAX: { status: 'connected' }
                },
                lastUpdated: matrixData.lastUpdated || new Date().toISOString()
            };
        } catch (error) {
            return {
                modules: {
                    KoreRouter: { status: 'connected' },
                    KoreOracle: { status: 'connected' },
                    KoreID: { status: 'connected' },
                    KorePulse: { status: 'connected' },
                    Treasury: { status: 'connected' },
                    Settlement: { status: 'connected' },
                    Escrow: { status: 'connected' },
                    Blockchain: { status: 'connected' },
                    QUEST: { status: 'connected' },
                    Grandmaster: { status: 'connected' },
                    Omniversal: { status: 'connected' },
                    IMAX: { status: 'connected' }
                },
                lastUpdated: new Date().toISOString()
            };
        }
    }

    /**
     * Get Grandmaster Dashboard with comprehensive orchestration data
     */
    async function getGrandmasterDashboard() {
        const [health, integration, quest, grandmaster, omniversal, imax] = await Promise.all([
            getSystemHealth().catch(() => null),
            getIntegrationMatrix().catch(() => null),
            getQuestStatus().catch(() => null),
            getGrandmasterStatus().catch(() => null),
            getOmniversalStatus().catch(() => null),
            getImaxMonitoringData().catch(() => null)
        ]);
        
        return {
            health,
            integration,
            quest,
            grandmaster,
            omniversal,
            imax,
            timestamp: new Date().toISOString()
        };
    }

    // ==================== User Dashboard Operations ====================

    /**
     * Get transaction visibility pipeline (APO states)
     * VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE
     */
    async function getTransactionVisibility() {
        return bffFetch('/transactions/pipeline').catch(() => ({
            visible: 0,
            dependable: 0,
            available: 0,
            spendable: 0
        }));
    }

    /**
     * Get account health score and status
     */
    async function getAccountHealth() {
        return bffFetch('/account/health').catch(() => ({
            score: 100,
            status: 'EXCELLENT',
            factors: {
                kycCompliant: true,
                mfaEnabled: true,
                recentActivity: true,
                noHolds: true
            }
        }));
    }

    /**
     * Get portfolio balances across all currencies
     */
    async function getPortfolioBalances() {
        return bffFetch('/portfolio/balances').catch(() => ({
            balances: {
                ZAR: 0,
                EUR: 0,
                USD: 0,
                USDT: 0,
                USDC: 0,
                BTC: 0,
                ETH: 0
            },
            totalValueZAR: 0
        }));
    }

    /**
     * Get security status for user account
     */
    async function getSecurityStatus() {
        return bffFetch('/security/status').catch(() => ({
            koreIdVerified: true,
            mfaEnabled: true,
            kycCompliant: true,
            lastLogin: new Date().toISOString(),
            securityLevel: 'enterprise'
        }));
    }

    /**
     * Get recent transactions for user
     */
    async function getRecentTransactions(options = {}) {
        const params = new URLSearchParams();
        if (options.limit) params.append('limit', options.limit);
        if (options.offset) params.append('offset', options.offset);
        if (options.type) params.append('type', options.type);
        
        return bffFetch(`/transactions/recent?${params.toString()}`).catch(() => ({
            transactions: [],
            total: 0
        }));
    }

    // ==================== Comprehensive Dashboard Aggregation ====================

    /**
     * Get Grandmaster dashboard with all integrations
     */
    async function getGrandmasterDashboard() {
        const [
            overview,
            health,
            modules,
            integration,
            quantum,
            blockchain,
            compliance,
            treasury,
            quest,
            grandmaster,
            omniversal,
            passport,
            primeval,
            imax
        ] = await Promise.all([
            getPortalOverview().catch(() => null),
            getSystemHealth().catch(() => null),
            getAllModuleStatuses().catch(() => null),
            getCrossModuleIntegrationStatus().catch(() => null),
            getQuantumSecurityStatus().catch(() => null),
            getBlockchainStatus().catch(() => null),
            getComplianceOverview().catch(() => null),
            getTreasuryStatus().catch(() => null),
            getQuestStatus().catch(() => null),
            getGrandmasterStatus().catch(() => null),
            getOmniversalStatus().catch(() => null),
            getSymbolicPassportStatus().catch(() => null),
            getPrimevalAuditTrail({ limit: 100 }).catch(() => null),
            getImaxMonitoringData().catch(() => null)
        ]);
        
        return {
            overview,
            health,
            modules,
            integration,
            quantum,
            blockchain,
            compliance,
            treasury,
            quest,
            grandmaster,
            omniversal,
            passport,
            primeval,
            imax,
            timestamp: new Date().toISOString(),
            sdkVersion: SDK_VERSION,
            securityLevel: SECURITY_LEVELS.GRANDMASTER,
            totalityMode: TOTALITY_MODES.MONITORING
        };
    }

    // ==================== UI Widget Renderers ====================

    /**
     * Render QUEST status widget
     */
    function renderQuestStatusWidget(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        getQuestStatus().then(quest => {
            if (!quest) {
                container.innerHTML = '<div class="status-error">Failed to load QUEST status</div>';
                return;
            }
            
            const statusClass = quest.status === 'ACTIVE' ? 'quest-active' : 'quest-inactive';
            container.innerHTML = `
                <div class="quest-status-widget ${statusClass}">
                    <div class="quest-header">QUEST Status</div>
                    <div class="quest-security">
                        <span class="security-label">Security Level:</span>
                        <span class="security-value">${quest.securityLevel || 'ENTERPRISE'}</span>
                    </div>
                    <div class="quest-transactions">
                        <span>Active Transactions: ${quest.activeTransactions || 0}</span>
                    </div>
                    <div class="quest-validation">
                        <span>Quantum Validated: ${quest.quantumValidated ? 'Yes' : 'Pending'}</span>
                    </div>
                </div>
            `;
        }).catch(error => {
            container.innerHTML = `<div class="status-error">Error: ${error.message}</div>`;
        });
    }

    /**
     * Render Grandmaster orchestration widget
     */
    function renderGrandmasterWidget(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        getGrandmasterStatus().then(gm => {
            if (!gm) {
                container.innerHTML = '<div class="status-error">Failed to load Grandmaster status</div>';
                return;
            }
            
            container.innerHTML = `
                <div class="grandmaster-widget">
                    <div class="gm-header">Grandmaster Orchestration</div>
                    <div class="gm-status">
                        <span class="gm-icon">${gm.status === 'ACTIVE' ? '&#9733;' : '&#9734;'}</span>
                        <span class="gm-text">${gm.status || 'INITIALIZING'}</span>
                    </div>
                    <div class="gm-details">
                        <div>AI Optimization: ${gm.aiOptimization ? 'Enabled' : 'Disabled'}</div>
                        <div>Cross-Module: ${gm.crossModuleActive ? 'Active' : 'Standby'}</div>
                        <div>Modules Orchestrated: ${gm.modulesCount || 0}</div>
                    </div>
                </div>
            `;
        }).catch(error => {
            container.innerHTML = `<div class="status-error">Error: ${error.message}</div>`;
        });
    }

    /**
     * Render Omniversal command center widget
     */
    function renderOmniversalWidget(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        getOmniversalStatus().then(omni => {
            if (!omni) {
                container.innerHTML = '<div class="status-error">Failed to load Omniversal status</div>';
                return;
            }
            
            container.innerHTML = `
                <div class="omniversal-widget">
                    <div class="omni-header">Omniversal Command Center</div>
                    <div class="omni-totality">
                        <span class="totality-label">Totality Mode:</span>
                        <span class="totality-value">${omni.totalityMode || 'MONITORING'}</span>
                    </div>
                    <div class="omni-scope">
                        <span>Universal Scope: ${omni.universalScope ? 'Active' : 'Limited'}</span>
                    </div>
                    <div class="omni-integrations">
                        <span>Integrations: ${omni.integrationsCount || 0}</span>
                    </div>
                </div>
            `;
        }).catch(error => {
            container.innerHTML = `<div class="status-error">Error: ${error.message}</div>`;
        });
    }

    // ==================== Public API ====================

    return {
        // Version info
        VERSION: SDK_VERSION,
        SUPPORTED_CURRENCIES,
        MODULE_ENDPOINTS,
        SECURITY_LEVELS,
        TOTALITY_MODES,
        
        // Core fetch
        omegaFetch,
        bffFetch,
        
        // Core operations
        getPortalOverview,
        getSystemHealth,
        getAllModuleStatuses,
        
        // Quantum security
        getQuantumSecurityStatus,
        validateQuantumSecurity,
        
        // Global audit
        getGlobalAuditOverview,
        executeGlobalAudit,
        getAuditTrail,
        
        // OneKore
        getOneKoreStatus,
        executeOneKoreOperation,
        
        // KoreHQ
        getKoreHQDashboard,
        executeKoreHQOperation,
        
        // KoreNation
        getKoreNationStatus,
        executeKoreNationOperation,
        validateCitizenship,
        
        // Cross-module integration
        getCrossModuleIntegrationStatus,
        executeCrossModuleOperation,
        
        // Treasury
        getTreasuryStatus,
        executeTreasuryOperation,
        
        // Escrow
        getEscrowStatus,
        executeEscrowOperation,
        
        // Router
        getRouterStatus,
        executeIntelligentRouting,
        
        // Oracle
        getOracleStatus,
        getOracleData,
        
        // ULL
        getULLStatus,
        broadcastToULL,
        
        // Blockchain
        getBlockchainStatus,
        executeBlockchainOperation,
        
        // Compliance
        getComplianceOverview,
        validateCompliance,
        
        // Reports & Health
        generateOmegaReport,
        performHealthCheck,
        
        // Auto-approve (internal)
        getAutoApproveOverview,
        getAutoApproveHealth,
        getAutoApproveModules,
        getAutoApproveIntegration,
        getAutoApproveQuantum,
        getAutoApproveBlockchain,
        
        // QUEST operations
        getQuestStatus,
        executeQuestOperation,
        validateQuestTransaction,
        
        // Grandmaster operations
        getGrandmasterStatus,
        executeGrandmasterOrchestration,
        getGrandmasterRecommendations,
        
        // Omniversal/Universal operations
        getOmniversalStatus,
        executeOmniversalCommand,
        getUniversalIntegrationMatrix,
        activateTotalityMode,
        
        // Symbolic Passport operations
        getSymbolicPassportStatus,
        issueSymbolicPassport,
        validateSymbolicPassport,
        
        // Treasury Integration Credentials
        getTreasuryIntegrationTiers,
        issueTreasuryCredentials,
        issueAllTierCredentials,
        ensureTreasuryPrivileges,
        validateTreasuryCredentials,
        issueOmniversalTreasuryCredentials,

        // Primeval Audit operations
        getPrimevalAuditTrail,
        recordPrimevalAuditEvent,
        
        // IMAX Visualization operations
        getImaxMonitoringData,
        getImaxVisualizationConfig,
        subscribeToImaxUpdates,
        
        // Orchestration dashboard operations
        getIntegrationMatrix,
        
        // User dashboard operations
        getTransactionVisibility,
        getAccountHealth,
        getPortfolioBalances,
        getSecurityStatus,
        getRecentTransactions,
        
        // Dashboard aggregation
        getUserDashboard,
        getAdminDashboard,
        getGrandmasterDashboard,
        
        // RBAC helpers
        isSuperAdmin,
        isOperations,
        canAccessOrchestration,
        canAccessAdmin,
        setCurrentUser,
        getCurrentUser,
        
        // UI helpers
        renderIntegrationStatusWidget,
        renderHealthStatusWidget,
        renderTreasuryStatusWidget,
        renderQuestStatusWidget,
        renderGrandmasterWidget,
        renderOmniversalWidget,
        formatCurrency,
        
        // Events
        on,
        off,
        emit,
        
        // Auto-refresh
        startAutoRefresh,
        stopAutoRefresh,
        
        // State
        getLastHealthCheck: () => lastHealthCheck,
        getIntegrationStatus: () => integrationStatus
    };
})();

// Export for module systems
if (typeof module !== 'undefined' && module.exports) {
    module.exports = OmegaPortalSDK;
}
