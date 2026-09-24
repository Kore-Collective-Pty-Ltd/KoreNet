/**
 * KoreNet Core Library
 * Shared utilities for all KoreNet portals
 * Provides: BFF API wrapper, authentication, RBAC, polling, FX helpers, error handling
 */

const KoreCore = (() => {
    const BFF_BASE = '/api/bff';
    
    const CURRENCIES = {
        FIAT: ['USD', 'EUR', 'GBP', 'ZAR', 'AED'],
        CRYPTO: ['BTC', 'ETH', 'USDT', 'USDC', 'BNB', 'SOL']
    };
    
    let currentUser = null;
    let userRoles = [];
    
    /**
     * Enhanced fetch wrapper with credentials, error handling, and 401 redirect
     */
    async function bffFetch(endpoint, options = {}) {
        const url = endpoint.startsWith('http') ? endpoint : `${BFF_BASE}${endpoint}`;
        
        const defaultOptions = {
            credentials: 'include',
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            }
        };
        
        const mergedOptions = { ...defaultOptions, ...options };
        
        try {
            const response = await fetch(url, mergedOptions);
            
            if (response.status === 401) {
                window.location.href = '/login';
                throw new Error('Unauthorized - redirecting to login');
            }
            
            if (response.status === 403) {
                throw new Error('Access forbidden - insufficient permissions');
            }
            
            if (response.status === 404) {
                throw new Error('Resource not found');
            }
            
            if (response.status >= 500) {
                throw new Error(`Server error (${response.status}) - please try again`);
            }
            
            if (response.ok) {
                const contentType = response.headers.get('content-type');
                if (contentType && contentType.includes('application/json')) {
                    return await response.json();
                }
                return response;
            }
            
            let errorMessage = `Request failed with status ${response.status}`;
            try {
                const errorData = await response.json();
                errorMessage = errorData.message || errorData.error || errorMessage;
            } catch (e) {
            }
            
            throw new Error(errorMessage);
            
        } catch (error) {
            console.error('BFF Fetch Error:', error);
            throw error;
        }
    }
    
    /**
     * Get current authenticated user info
     * @param {Object} options - Options for the whoAmI call
     * @param {boolean} options.redirectOnError - Whether to redirect to login on error (default: true)
     */
    async function whoAmI(options = {}) {
        const { redirectOnError = true } = options;
        
        if (currentUser) {
            return currentUser;
        }
        
        try {
            const userData = await bffFetchSafe('/whoami');
            
            if (!userData || !userData.authenticated) {
                if (redirectOnError) {
                    window.location.href = '/login';
                }
                return null;
            }
            
            currentUser = userData;
            userRoles = userData.roles || [];
            
            return userData;
        } catch (error) {
            console.error('WhoAmI error:', error);
            if (redirectOnError) {
                window.location.href = '/login';
            }
            return null;
        }
    }
    
    /**
     * Safe fetch wrapper that doesn't redirect on 401 errors
     */
    async function bffFetchSafe(endpoint, options = {}) {
        const url = endpoint.startsWith('http') ? endpoint : `${BFF_BASE}${endpoint}`;
        
        const defaultOptions = {
            credentials: 'include',
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            }
        };
        
        const mergedOptions = { ...defaultOptions, ...options };
        
        try {
            const response = await fetch(url, mergedOptions);
            
            // Don't redirect on 401, just return null
            if (response.status === 401) {
                console.warn('Unauthorized - not redirecting');
                return null;
            }
            
            if (response.ok) {
                const contentType = response.headers.get('content-type');
                if (contentType && contentType.includes('application/json')) {
                    return await response.json();
                }
                return response;
            }
            
            return null;
        } catch (error) {
            console.error('BFF Fetch Safe Error:', error);
            return null;
        }
    }
    
    /**
     * Check if current user has a specific role
     */
    function hasRole(role) {
        if (!currentUser) {
            return false;
        }
        
        if (userRoles.includes('SuperAdmin')) {
            return true;
        }
        
        return userRoles.includes(role);
    }
    
    /**
     * Check if current user has any of the specified roles
     */
    function hasAnyRole(...roles) {
        return roles.some(role => hasRole(role));
    }
    
    /**
     * Get user's primary role (highest privilege)
     */
    function getPrimaryRole() {
        const roleHierarchy = ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'];
        
        for (const role of roleHierarchy) {
            if (userRoles.includes(role)) {
                return role;
            }
        }
        
        return 'Cardholder'; // Default
    }
    
    /**
     * Polling helper for async operations (e.g., PDF generation)
     */
    async function poll(endpoint, options = {}) {
        const {
            interval = 2000,
            maxAttempts = 60,
            condition = (data) => data.status === 'completed',
            onProgress = null
        } = options;
        
        let attempts = 0;
        
        return new Promise((resolve, reject) => {
            const pollInterval = setInterval(async () => {
                attempts++;
                
                try {
                    const data = await bffFetch(endpoint);
                    
                    if (onProgress) {
                        onProgress(data, attempts);
                    }
                    
                    if (condition(data)) {
                        clearInterval(pollInterval);
                        resolve(data);
                    } else if (data.status === 'failed' || data.status === 'error') {
                        clearInterval(pollInterval);
                        reject(new Error(data.error || 'Operation failed'));
                    } else if (attempts >= maxAttempts) {
                        clearInterval(pollInterval);
                        reject(new Error('Polling timeout - operation took too long'));
                    }
                } catch (error) {
                    clearInterval(pollInterval);
                    reject(error);
                }
            }, interval);
        });
    }
    
    /**
     * Currency formatting helper
     */
    function formatCurrency(amount, currency = 'USD') {
        const numAmount = typeof amount === 'string' ? parseFloat(amount) : amount;
        
        if (isNaN(numAmount)) {
            return `${currency} 0.00`;
        }
        
        if (CURRENCIES.CRYPTO.includes(currency)) {
            if (currency === 'BTC') {
                return `${numAmount.toFixed(8)} BTC`;
            } else if (currency === 'ETH' || currency === 'BNB' || currency === 'SOL') {
                return `${numAmount.toFixed(6)} ${currency}`;
            } else {
                return `${numAmount.toFixed(2)} ${currency}`;
            }
        }
        
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: currency,
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        }).format(numAmount);
    }
    
    /**
     * Get FX rate from KoreOracle
     */
    async function getFxRate(fromCurrency, toCurrency) {
        try {
            const rates = await bffFetch('/fx-rates');
            
            if (rates && rates[fromCurrency] && rates[fromCurrency][toCurrency]) {
                return rates[fromCurrency][toCurrency];
            }
            
            const fallbackRates = {
                'GBP': { 'USD': 1.27, 'EUR': 1.17, 'ZAR': 23.0 },
                'EUR': { 'USD': 1.08, 'GBP': 0.85, 'ZAR': 19.5 },
                'USD': { 'GBP': 0.79, 'EUR': 0.92, 'ZAR': 18.0 },
                'ZAR': { 'USD': 0.055, 'GBP': 0.043, 'EUR': 0.051 }
            };
            
            if (fallbackRates[fromCurrency] && fallbackRates[fromCurrency][toCurrency]) {
                return fallbackRates[fromCurrency][toCurrency];
            }
            
            return 1.0;
        } catch (error) {
            console.error('FX rate fetch error:', error);
            return 1.0;
        }
    }
    
    /**
     * Convert amount between currencies
     */
    async function convertCurrency(amount, fromCurrency, toCurrency) {
        if (fromCurrency === toCurrency) {
            return amount;
        }
        
        const rate = await getFxRate(fromCurrency, toCurrency);
        return amount * rate;
    }
    
    /**
     * Date/time formatter
     */
    function formatDateTime(dateString, options = {}) {
        const {
            includeTime = true,
            includeSeconds = false,
            timezone = 'UTC'
        } = options;
        
        const date = new Date(dateString);
        
        if (isNaN(date.getTime())) {
            return 'Invalid Date';
        }
        
        const dateOptions = {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            timeZone: timezone
        };
        
        if (includeTime) {
            dateOptions.hour = '2-digit';
            dateOptions.minute = '2-digit';
            if (includeSeconds) {
                dateOptions.second = '2-digit';
            }
        }
        
        return new Intl.DateTimeFormat('en-US', dateOptions).format(date);
    }
    
    /**
     * Relative time formatter (e.g., "2 hours ago")
     */
    function formatRelativeTime(dateString) {
        const date = new Date(dateString);
        const now = new Date();
        const diffMs = now - date;
        const diffSec = Math.floor(diffMs / 1000);
        const diffMin = Math.floor(diffSec / 60);
        const diffHour = Math.floor(diffMin / 60);
        const diffDay = Math.floor(diffHour / 24);
        
        if (diffSec < 60) {
            return 'Just now';
        } else if (diffMin < 60) {
            return `${diffMin} minute${diffMin > 1 ? 's' : ''} ago`;
        } else if (diffHour < 24) {
            return `${diffHour} hour${diffHour > 1 ? 's' : ''} ago`;
        } else if (diffDay < 7) {
            return `${diffDay} day${diffDay > 1 ? 's' : ''} ago`;
        } else {
            return formatDateTime(dateString, { includeTime: false });
        }
    }
    
    /**
     * Unified error mapping
     */
    function mapError(error) {
        const errorMessage = error.message || error.toString();
        
        const errorMap = {
            'Unauthorized': 'Your session has expired. Please log in again.',
            'Access forbidden': 'You do not have permission to perform this action.',
            'Resource not found': 'The requested resource could not be found.',
            'Server error': 'A server error occurred. Please try again later.',
            'Network error': 'Network connection failed. Please check your internet connection.'
        };
        
        for (const [key, value] of Object.entries(errorMap)) {
            if (errorMessage.includes(key)) {
                return value;
            }
        }
        
        return errorMessage;
    }
    
    /**
     * Logout helper
     */
    async function logout() {
        try {
            await bffFetch('/logout', { method: 'POST' });
        } catch (error) {
            console.error('Logout error:', error);
        } finally {
            currentUser = null;
            userRoles = [];
            window.location.href = '/login';
        }
    }
    
    /**
     * Generate UETR (Unique End-to-End Transaction Reference)
     */
    function generateUETR() {
        const chars = '0123456789abcdef';
        let uetr = '';
        for (let i = 0; i < 36; i++) {
            if (i === 8 || i === 13 || i === 18 || i === 23) {
                uetr += '-';
            } else {
                uetr += chars[Math.floor(Math.random() * chars.length)];
            }
        }
        return uetr.toUpperCase();
    }
    
    /**
     * Validate IBAN
     */
    function validateIBAN(iban) {
        const ibanRegex = /^[A-Z]{2}[0-9]{2}[A-Z0-9]+$/;
        return ibanRegex.test(iban.replace(/\s/g, ''));
    }
    
    /**
     * Validate SWIFT/BIC
     */
    function validateSWIFT(swift) {
        const swiftRegex = /^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$/;
        return swiftRegex.test(swift.replace(/\s/g, ''));
    }
    
    /**
     * Check if user can access orchestration features (Operations or SuperAdmin)
     */
    function canAccessOrchestration() {
        return hasAnyRole('SuperAdmin', 'Operations', 'Admin');
    }
    
    /**
     * Check if user is a SuperAdmin
     */
    function isSuperAdmin() {
        return hasRole('SuperAdmin');
    }
    
    /**
     * Get omega portal BFF endpoints
     */
    function getOmegaBFFEndpoints() {
        return {
            overview: '/orchestration/omega/overview',
            health: '/orchestration/omega/health',
            modules: '/orchestration/omega/modules',
            integration: '/orchestration/omega/integration',
            quantum: '/orchestration/omega/quantum',
            blockchain: '/orchestration/omega/blockchain',
            treasury: '/orchestration/omega/treasury',
            treasuryExecute: '/orchestration/omega/treasury/execute',
            auditOverview: '/orchestration/omega/audit/overview',
            auditExecute: '/orchestration/omega/audit/execute',
            auditTrail: '/orchestration/omega/audit/trail',
            oneKore: '/orchestration/omega/onekore/status',
            koreHQ: '/orchestration/omega/korehq/dashboard',
            koreNation: '/orchestration/omega/korenation/status',
            healthCheck: '/orchestration/omega/health/check',
            reports: '/orchestration/omega/reports/generate'
        };
    }
    
    /**
     * Fetch omega portal overview via BFF
     */
    async function getOmegaOverview() {
        return bffFetch(getOmegaBFFEndpoints().overview);
    }
    
    /**
     * Fetch omega system health via BFF
     */
    async function getOmegaHealth() {
        return bffFetch(getOmegaBFFEndpoints().health);
    }
    
    /**
     * Fetch omega module statuses via BFF
     */
    async function getOmegaModules() {
        return bffFetch(getOmegaBFFEndpoints().modules);
    }
    
    /**
     * Fetch omega integration status via BFF
     */
    async function getOmegaIntegration() {
        return bffFetch(getOmegaBFFEndpoints().integration);
    }
    
    /**
     * Fetch omega treasury status via BFF
     */
    async function getOmegaTreasury() {
        return bffFetch(getOmegaBFFEndpoints().treasury);
    }
    
    /**
     * Execute omega treasury operation via BFF
     */
    async function executeOmegaTreasury(request) {
        return bffFetch(getOmegaBFFEndpoints().treasuryExecute, {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }
    
    /**
     * Perform omega health check via BFF
     */
    async function performOmegaHealthCheck() {
        return bffFetch(getOmegaBFFEndpoints().healthCheck, {
            method: 'POST'
        });
    }
    
    /**
     * Generate omega report via BFF
     */
    async function generateOmegaReport(request) {
        return bffFetch(getOmegaBFFEndpoints().reports, {
            method: 'POST',
            body: JSON.stringify(request)
        });
    }

    return {
        bffFetch,
        bffFetchSafe,
        whoAmI,
        hasRole,
        hasAnyRole,
        getPrimaryRole,
        poll,
        logout,
        
        formatCurrency,
        getFxRate,
        convertCurrency,
        
        formatDateTime,
        formatRelativeTime,
        
        mapError,
        
        validateIBAN,
        validateSWIFT,
        generateUETR,
        
        canAccessOrchestration,
        isSuperAdmin,
        
        getOmegaBFFEndpoints,
        getOmegaOverview,
        getOmegaHealth,
        getOmegaModules,
        getOmegaIntegration,
        getOmegaTreasury,
        executeOmegaTreasury,
        performOmegaHealthCheck,
        generateOmegaReport,
        
        CURRENCIES,
        BFF_BASE,
        
        getCurrentUser: () => currentUser,
        getUserRoles: () => userRoles
    };
})();
