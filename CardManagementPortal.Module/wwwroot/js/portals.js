/**
 * KoreNet Portal Registry
 * Defines all portals, their routes, RBAC requirements, and linked BFF endpoints
 */

const KorePortals = {
    portals: [
        {
            id: 'dashboard',
            name: 'Dashboard',
            path: '/dashboard.html',
            route: '/dashboard',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'],
            category: 'core',
            icon: '📊',
            description: 'Main dashboard with account overview',
            endpoints: ['/api/bff/whoami', '/api/bff/cards/summary']
        },
        {
            id: 'portal',
            name: 'Cards',
            path: '/portal.html',
            route: '/portal',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'],
            category: 'core',
            icon: '💳',
            description: 'Card management portal',
            endpoints: ['/api/bff/cards', '/api/bff/cards/request', '/api/bff/cards/load']
        },
        {
            id: 'banking',
            name: 'Banking',
            path: '/banking.html',
            route: '/banking',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'],
            category: 'financial',
            icon: '🏦',
            description: 'Bank account management',
            endpoints: ['/api/bff/bank-accounts', '/api/bff/bank-accounts/link']
        },
        {
            id: 'crypto',
            name: 'Crypto',
            path: '/crypto.html',
            route: '/crypto',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'],
            category: 'financial',
            icon: '₿',
            description: 'Digital asset management',
            endpoints: ['/api/bff/crypto/wallets', '/api/bff/crypto/transfer']
        },
        {
            id: 'vaults',
            name: 'Vaults',
            path: '/vaults.html',
            route: '/vaults',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'],
            category: 'financial',
            icon: '🔐',
            description: 'Vault management and custody',
            endpoints: ['/api/bff/vaults', '/api/bff/vaults/create']
        },
        
        {
            id: 'payments',
            name: 'Payments',
            path: '/payments.html',
            route: '/payments',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'],
            category: 'financial',
            icon: '💸',
            description: 'Payment processing with automated PDF generation',
            endpoints: ['/api/bff/initiate-payment', '/api/bff/postpaymentreport', '/api/bff/payment-history']
        },
        {
            id: 'treasury',
            name: 'Treasury',
            path: '/treasury.html',
            route: '/treasury',
            roles: ['SuperAdmin', 'Operations'],
            category: 'financial',
            icon: '💰',
            description: 'Treasury and liquidity management',
            endpoints: ['/api/bff/treasury/liquidity', '/api/bff/fx-rates', '/api/bff/treasury/drawdowns']
        },
        {
            id: 'settlement',
            name: 'Settlement',
            path: '/settlement.html',
            route: '/settlement',
            roles: ['SuperAdmin', 'Operations'],
            category: 'financial',
            icon: '⚖️',
            description: 'Settlement rails and routing',
            endpoints: ['/api/bff/settlement/rails', '/api/bff/routing/intelligence', '/api/bff/settlement/finality']
        },
        
        {
            id: 'ops',
            name: 'Operations',
            path: '/ops.html',
            route: '/ops',
            roles: ['SuperAdmin', 'Operations'],
            category: 'operations',
            icon: '⚙️',
            description: 'Operations center and workflow management',
            endpoints: ['/api/bff/ops-center/summary', '/api/bff/ops-center/workflows', '/api/bff/ops-center/exceptions']
        },
        {
            id: 'monitoring',
            name: 'Monitoring',
            path: '/monitoring.html',
            route: '/monitoring',
            roles: ['SuperAdmin', 'Operations'],
            category: 'operations',
            icon: '📡',
            description: 'Real-time system monitoring with KorePulse',
            endpoints: ['/api/bff/monitoring/summary', '/api/bff/monitoring/services', '/api/bff/monitoring/alerts']
        },
        {
            id: 'orchestration',
            name: 'Orchestration',
            path: '/orchestration.html',
            route: '/orchestration',
            roles: ['SuperAdmin', 'Operations'],
            category: 'operations',
            icon: '🎼',
            description: 'System orchestration and integration',
            endpoints: ['/api/bff/orchestration/status', '/api/bff/orchestration/workflows']
        },
        
        {
            id: 'security',
            name: 'Security',
            path: '/security.html',
            route: '/security',
            roles: ['SuperAdmin'],
            category: 'security',
            icon: '🔒',
            description: 'Security and authorization management',
            endpoints: ['/api/bff/security/roles', '/api/bff/security/permissions', '/api/bff/security/audit']
        },
        {
            id: 'verifications',
            name: 'Verifications',
            path: '/verifications.html',
            route: '/verifications',
            roles: ['SuperAdmin', 'Operations'],
            category: 'security',
            icon: '✅',
            description: 'KYC/KYB/AML verifications',
            endpoints: ['/api/bff/verifications/kyc', '/api/bff/verifications/aml', '/api/bff/verifications/status']
        },
        
        {
            id: 'admin',
            name: 'Admin',
            path: '/admin.html',
            route: '/admin',
            roles: ['SuperAdmin'],
            category: 'admin',
            icon: '👑',
            description: 'System administration and tenant management',
            endpoints: ['/api/bff/admin/tenants', '/api/bff/admin/users', '/api/bff/admin/config']
        },
        {
            id: 'support',
            name: 'Support',
            path: '/support.html',
            route: '/support',
            roles: ['SuperAdmin', 'Operations'],
            category: 'admin',
            icon: '🎧',
            description: 'Support portal and ticketing',
            endpoints: ['/api/bff/support/tickets', '/api/bff/support/knowledge-base']
        },
        {
            id: 'client',
            name: 'Client Portal',
            path: '/client.html',
            route: '/client',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'],
            category: 'admin',
            icon: '👥',
            description: 'Client-facing portal with RBAC filtering',
            endpoints: ['/api/bff/client/profile', '/api/bff/client/transactions']
        },
        
        {
            id: 'unified',
            name: 'Unified Portal',
            path: '/unified.html',
            route: '/unified',
            roles: ['SuperAdmin', 'Operations'],
            category: 'unified',
            icon: '🌐',
            description: 'Unified cross-service aggregation',
            endpoints: ['/api/bff/unified/dashboard', '/api/bff/unified/search']
        },
        {
            id: 'onekore',
            name: 'One Kore',
            path: '/onekore.html',
            route: '/onekore',
            roles: ['SuperAdmin', 'Operations'],
            category: 'unified',
            icon: '⭐',
            description: 'One Kore global portal',
            endpoints: ['/api/bff/onekore/global-search', '/api/bff/onekore/analytics']
        },
        
        {
            id: 'benjii',
            name: 'Benjii Command Center',
            path: '/benjii.html',
            route: '/benjii',
            roles: ['SuperAdmin'],
            category: 'specialty',
            icon: '🎖️',
            description: 'Benjii Command Center',
            endpoints: ['/api/bff/benjii/command', '/api/bff/benjii/operations']
        },
        {
            id: 'sentinel',
            name: 'Sentinel',
            path: '/sentinel.html',
            route: '/sentinel',
            roles: ['SuperAdmin', 'Operations'],
            category: 'specialty',
            icon: '🛡️',
            description: 'Sentinel monitoring and protection',
            endpoints: ['/api/bff/sentinel/threats', '/api/bff/sentinel/protection']
        },
        {
            id: 'bonds',
            name: 'Bonds',
            path: '/bonds.html',
            route: '/bonds',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'],
            category: 'specialty',
            icon: '📜',
            description: 'Bond issuance and custody',
            endpoints: ['/api/bff/bonds/issue', '/api/bff/bonds/custody', '/api/bff/bonds/transfers']
        },
        
        {
            id: 'korechain',
            name: 'KoreChain',
            path: '/korechain.html',
            route: '/korechain',
            roles: ['SuperAdmin', 'Operations'],
            category: 'blockchain',
            icon: '⛓️',
            description: 'KoreChain blockchain operations',
            endpoints: ['/api/bff/korechain/anchoring', '/api/bff/korechain/broadcast']
        },
        {
            id: 'korepay',
            name: 'KorePay',
            path: '/korepay.html',
            route: '/korepay',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'],
            category: 'blockchain',
            icon: '💳',
            description: 'KorePay payment processing',
            endpoints: ['/api/bff/korepay/process', '/api/bff/korepay/history']
        },
        {
            id: 'sahara',
            name: 'Sahara Sands/RRR',
            path: '/sahara.html',
            route: '/sahara',
            roles: ['SuperAdmin', 'Operations'],
            category: 'blockchain',
            icon: '🏜️',
            description: 'Sahara Sands/RRR operations',
            endpoints: ['/api/bff/sahara/operations', '/api/bff/sahara/rrr']
        },
        {
            id: 'dex',
            name: 'DEX CryptoHost',
            path: '/dex.html',
            route: '/dex',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'],
            category: 'blockchain',
            icon: '🔄',
            description: 'Decentralized exchange and crypto hosting',
            endpoints: ['/api/bff/dex/liquidity', '/api/bff/dex/swap', '/api/bff/dex/pools']
        },
        {
            id: 'exchange',
            name: 'Exchange',
            path: '/exchange.html',
            route: '/exchange',
            roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'],
            category: 'blockchain',
            icon: '💱',
            description: 'Cryptocurrency exchange',
            endpoints: ['/api/bff/exchange/markets', '/api/bff/exchange/trade', '/api/bff/exchange/orders']
        }
    ],
    
    /**
     * Get portal by ID
     */
    getPortal(id) {
        return this.portals.find(p => p.id === id);
    },
    
    /**
     * Get portals by category
     */
    getPortalsByCategory(category) {
        return this.portals.filter(p => p.category === category);
    },
    
    /**
     * Get portals accessible to user based on roles
     */
    getAccessiblePortals(userRoles = []) {
        if (!userRoles || userRoles.length === 0) {
            return [];
        }
        
        if (userRoles.includes('SuperAdmin')) {
            return this.portals;
        }
        
        return this.portals.filter(portal => 
            portal.roles.some(role => userRoles.includes(role))
        );
    },
    
    /**
     * Get navigation items for user
     */
    getNavigationItems(userRoles = []) {
        const accessible = this.getAccessiblePortals(userRoles);
        
        const grouped = {};
        accessible.forEach(portal => {
            if (!grouped[portal.category]) {
                grouped[portal.category] = [];
            }
            grouped[portal.category].push(portal);
        });
        
        return grouped;
    },
    
    /**
     * Check if user has access to portal
     */
    hasAccess(portalId, userRoles = []) {
        const portal = this.getPortal(portalId);
        if (!portal) return false;
        
        if (userRoles.includes('SuperAdmin')) {
            return true;
        }
        
        return portal.roles.some(role => userRoles.includes(role));
    },
    
    /**
     * Get all route rewrites needed for Program.cs
     */
    getRouteRewrites() {
        return this.portals.map(portal => ({
            route: portal.route,
            file: portal.path
        }));
    },
    
    /**
     * Get all BFF endpoints used across portals
     */
    getAllEndpoints() {
        const endpoints = new Set();
        this.portals.forEach(portal => {
            portal.endpoints.forEach(endpoint => endpoints.add(endpoint));
        });
        return Array.from(endpoints).sort();
    }
};

if (typeof module !== 'undefined' && module.exports) {
    module.exports = KorePortals;
}
