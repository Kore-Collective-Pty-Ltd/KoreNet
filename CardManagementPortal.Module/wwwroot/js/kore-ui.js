/**
 * KoreNet UI Library
 * Shared UI components for all KoreNet portals
 * Provides: Header/nav injection, tab manager, modal manager, toasts, forms, tables, spinners
 */

const KoreUI = (() => {
    
    /**
     * Inject global header with navigation
     */
    function injectHeader(containerId = 'headerContainer', options = {}) {
        const {
            title = 'KoreNet Portal',
            gradient = 'linear-gradient(135deg, #1e3c72 0%, #2a5298 100%)',
            showNav = true
        } = options;
        
        const container = document.getElementById(containerId);
        if (!container) {
            console.error(`Header container #${containerId} not found`);
            return;
        }
        
        const user = KoreCore.getCurrentUser();
        const userEmail = user ? user.email : 'Loading...';
        
        const accessiblePortals = getAccessiblePortals();
        
        let navHTML = '';
        if (showNav && accessiblePortals.length > 0) {
            navHTML = `
                <div class="nav-links">
                    ${accessiblePortals.map(portal => `
                        <a href="${portal.path}" class="nav-link">${portal.name}</a>
                    `).join('')}
                </div>
            `;
        }
        
        container.innerHTML = `
            <div class="header" style="background: rgba(255, 255, 255, 0.95);">
                <div class="logo" style="background: ${gradient}; -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                    ${title}
                </div>
                ${navHTML}
                <div class="user-info">
                    <span class="user-email">${userEmail}</span>
                    <button class="btn btn-small" onclick="KoreCore.logout()">Logout</button>
                </div>
            </div>
        `;
    }
    
    /**
     * Get portals accessible to current user based on RBAC
     */
    function getAccessiblePortals() {
        const allPortals = [
            { name: 'Dashboard', path: '/dashboard.html', roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'] },
            { name: 'Cards', path: '/portal.html', roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'] },
            { name: 'Banking', path: '/banking.html', roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'] },
            { name: 'Payments', path: '/payments.html', roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'] },
            { name: 'Crypto', path: '/crypto.html', roles: ['SuperAdmin', 'Operations', 'CorporateAdmin', 'Cardholder'] },
            { name: 'Vaults', path: '/vaults.html', roles: ['SuperAdmin', 'Operations', 'CorporateAdmin'] },
            { name: 'Treasury', path: '/treasury.html', roles: ['SuperAdmin', 'Operations'] },
            { name: 'Settlement', path: '/settlement.html', roles: ['SuperAdmin', 'Operations'] },
            { name: 'Ops', path: '/ops.html', roles: ['SuperAdmin', 'Operations'] },
            { name: 'Monitoring', path: '/monitoring.html', roles: ['SuperAdmin', 'Operations'] },
            { name: 'Security', path: '/security.html', roles: ['SuperAdmin'] },
            { name: 'Admin', path: '/admin.html', roles: ['SuperAdmin'] },
            { name: 'Orchestration', path: '/orchestration.html', roles: ['SuperAdmin', 'Operations'] }
        ];
        
        return allPortals.filter(portal => 
            portal.roles.some(role => KoreCore.hasRole(role))
        );
    }
    
    /**
     * Tab manager
     */
    const TabManager = {
        init(tabsContainerId = 'tabs', contentPrefix = 'tab-') {
            const tabsContainer = document.getElementById(tabsContainerId);
            if (!tabsContainer) return;
            
            const tabs = tabsContainer.querySelectorAll('.tab');
            tabs.forEach(tab => {
                tab.addEventListener('click', () => {
                    const tabName = tab.getAttribute('data-tab');
                    this.switchTab(tabName, contentPrefix);
                });
            });
        },
        
        switchTab(tabName, contentPrefix = 'tab-') {
            document.querySelectorAll('.tab').forEach(tab => {
                tab.classList.remove('active');
                if (tab.getAttribute('data-tab') === tabName) {
                    tab.classList.add('active');
                }
            });
            
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
                content.style.display = 'none';
            });
            
            const activeContent = document.getElementById(`${contentPrefix}${tabName}`);
            if (activeContent) {
                activeContent.classList.add('active');
                activeContent.style.display = 'block';
            }
        }
    };
    
    /**
     * Modal manager
     */
    const ModalManager = {
        open(modalId) {
            const modal = document.getElementById(modalId);
            if (modal) {
                modal.classList.add('active');
                modal.style.display = 'flex';
            }
        },
        
        close(modalId) {
            const modal = document.getElementById(modalId);
            if (modal) {
                modal.classList.remove('active');
                modal.style.display = 'none';
            }
        },
        
        create(options = {}) {
            const {
                id = 'dynamicModal',
                title = 'Modal',
                content = '',
                buttons = [],
                onClose = null
            } = options;
            
            const existing = document.getElementById(id);
            if (existing) {
                existing.remove();
            }
            
            const modal = document.createElement('div');
            modal.id = id;
            modal.className = 'modal';
            
            const buttonsHTML = buttons.map(btn => `
                <button class="btn ${btn.className || ''}" onclick="${btn.onclick || ''}">${btn.text}</button>
            `).join('');
            
            modal.innerHTML = `
                <div class="modal-content">
                    <div class="modal-header">
                        <h2 class="modal-title">${title}</h2>
                        <button class="modal-close" onclick="KoreUI.ModalManager.close('${id}')">&times;</button>
                    </div>
                    <div class="modal-body">
                        ${content}
                    </div>
                    ${buttons.length > 0 ? `
                        <div class="modal-footer">
                            ${buttonsHTML}
                        </div>
                    ` : ''}
                </div>
            `;
            
            document.body.appendChild(modal);
            
            modal.addEventListener('click', (e) => {
                if (e.target === modal) {
                    this.close(id);
                    if (onClose) onClose();
                }
            });
            
            return modal;
        }
    };
    
    /**
     * Toast notification system
     */
    const Toast = {
        container: null,
        
        init() {
            if (!this.container) {
                this.container = document.createElement('div');
                this.container.id = 'toastContainer';
                this.container.style.cssText = `
                    position: fixed;
                    top: 20px;
                    right: 20px;
                    z-index: 10000;
                    display: flex;
                    flex-direction: column;
                    gap: 10px;
                `;
                document.body.appendChild(this.container);
            }
        },
        
        show(message, type = 'info', duration = 5000) {
            this.init();
            
            const toast = document.createElement('div');
            toast.className = `toast toast-${type}`;
            
            const colors = {
                success: '#48bb78',
                error: '#f56565',
                warning: '#ed8936',
                info: '#4299e1'
            };
            
            toast.style.cssText = `
                background: white;
                border-left: 4px solid ${colors[type] || colors.info};
                padding: 15px 20px;
                border-radius: 8px;
                box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
                min-width: 300px;
                max-width: 500px;
                animation: slideIn 0.3s ease-out;
            `;
            
            toast.innerHTML = `
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: 600; color: #2d3748;">${message}</span>
                    <button onclick="this.parentElement.parentElement.remove()" style="background: none; border: none; font-size: 20px; cursor: pointer; color: #718096;">&times;</button>
                </div>
            `;
            
            this.container.appendChild(toast);
            
            if (duration > 0) {
                setTimeout(() => {
                    toast.style.animation = 'slideOut 0.3s ease-in';
                    setTimeout(() => toast.remove(), 300);
                }, duration);
            }
        },
        
        success(message, duration) {
            this.show(message, 'success', duration);
        },
        
        error(message, duration) {
            this.show(message, 'error', duration);
        },
        
        warning(message, duration) {
            this.show(message, 'warning', duration);
        },
        
        info(message, duration) {
            this.show(message, 'info', duration);
        }
    };
    
    /**
     * Loading spinner
     */
    function showSpinner(containerId, message = 'Loading...') {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        container.innerHTML = `
            <div class="loading-spinner">
                <div class="spinner"></div>
                <p>${message}</p>
            </div>
        `;
    }
    
    function hideSpinner(containerId) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        const spinner = container.querySelector('.loading-spinner');
        if (spinner) {
            spinner.remove();
        }
    }
    
    /**
     * Table/Grid renderer
     */
    function renderTable(data, columns, options = {}) {
        const {
            className = 'data-table',
            emptyMessage = 'No data available',
            rowClick = null
        } = options;
        
        if (!data || data.length === 0) {
            return `<div class="empty-state">${emptyMessage}</div>`;
        }
        
        const headerHTML = `
            <thead>
                <tr>
                    ${columns.map(col => `<th>${col.header}</th>`).join('')}
                </tr>
            </thead>
        `;
        
        const rowsHTML = data.map((row, index) => {
            const rowHTML = columns.map(col => {
                const value = col.render ? col.render(row) : row[col.field];
                return `<td>${value}</td>`;
            }).join('');
            
            const clickHandler = rowClick ? `onclick="${rowClick}(${index})"` : '';
            return `<tr ${clickHandler}>${rowHTML}</tr>`;
        }).join('');
        
        return `
            <table class="${className}">
                ${headerHTML}
                <tbody>
                    ${rowsHTML}
                </tbody>
            </table>
        `;
    }
    
    /**
     * Form helpers
     */
    const FormHelpers = {
        getFormData(formId) {
            const form = document.getElementById(formId);
            if (!form) return null;
            
            const formData = new FormData(form);
            const data = {};
            
            for (const [key, value] of formData.entries()) {
                data[key] = value;
            }
            
            return data;
        },
        
        setFormData(formId, data) {
            const form = document.getElementById(formId);
            if (!form) return;
            
            Object.keys(data).forEach(key => {
                const input = form.querySelector(`[name="${key}"]`);
                if (input) {
                    input.value = data[key];
                }
            });
        },
        
        clearForm(formId) {
            const form = document.getElementById(formId);
            if (form) {
                form.reset();
            }
        },
        
        validateForm(formId, rules) {
            const data = this.getFormData(formId);
            const errors = {};
            
            Object.keys(rules).forEach(field => {
                const rule = rules[field];
                const value = data[field];
                
                if (rule.required && !value) {
                    errors[field] = `${field} is required`;
                }
                
                if (rule.minLength && value && value.length < rule.minLength) {
                    errors[field] = `${field} must be at least ${rule.minLength} characters`;
                }
                
                if (rule.pattern && value && !rule.pattern.test(value)) {
                    errors[field] = rule.message || `${field} is invalid`;
                }
                
                if (rule.custom && value) {
                    const customError = rule.custom(value);
                    if (customError) {
                        errors[field] = customError;
                    }
                }
            });
            
            return {
                valid: Object.keys(errors).length === 0,
                errors
            };
        }
    };
    
    /**
     * Status badge renderer
     */
    function renderStatusBadge(status) {
        const statusMap = {
            'active': { color: '#22543d', bg: '#c6f6d5', text: 'Active' },
            'pending': { color: '#744210', bg: '#feebc8', text: 'Pending' },
            'completed': { color: '#22543d', bg: '#c6f6d5', text: 'Completed' },
            'failed': { color: '#742a2a', bg: '#fed7d7', text: 'Failed' },
            'processing': { color: '#2c5282', bg: '#bee3f8', text: 'Processing' },
            'cancelled': { color: '#4a5568', bg: '#e2e8f0', text: 'Cancelled' }
        };
        
        const config = statusMap[status.toLowerCase()] || { color: '#4a5568', bg: '#e2e8f0', text: status };
        
        return `
            <span class="status-badge" style="background: ${config.bg}; color: ${config.color}; padding: 6px 14px; border-radius: 12px; font-size: 12px; font-weight: 600; display: inline-block;">
                ${config.text}
            </span>
        `;
    }
    
    /**
     * Card component renderer
     */
    function renderCard(options = {}) {
        const {
            title = '',
            content = '',
            footer = '',
            className = '',
            gradient = null
        } = options;
        
        const style = gradient ? `background: ${gradient};` : '';
        
        return `
            <div class="kore-card ${className}" style="${style}">
                ${title ? `<div class="card-header"><h3>${title}</h3></div>` : ''}
                <div class="card-body">${content}</div>
                ${footer ? `<div class="card-footer">${footer}</div>` : ''}
            </div>
        `;
    }
    
    /**
     * Stat card renderer
     */
    function renderStatCard(label, value, options = {}) {
        const {
            icon = '',
            trend = null,
            className = ''
        } = options;
        
        let trendHTML = '';
        if (trend) {
            const trendColor = trend > 0 ? '#48bb78' : '#f56565';
            const trendIcon = trend > 0 ? '↑' : '↓';
            trendHTML = `<span style="color: ${trendColor}; font-size: 14px; font-weight: 600;">${trendIcon} ${Math.abs(trend)}%</span>`;
        }
        
        return `
            <div class="stat-card ${className}">
                <div class="stat-label">${icon} ${label}</div>
                <div class="stat-value">${value}</div>
                ${trendHTML}
            </div>
        `;
    }
    
    /**
     * Progress bar renderer
     */
    function renderProgressBar(percentage, options = {}) {
        const {
            height = '8px',
            color = '#4299e1',
            showLabel = true
        } = options;
        
        return `
            <div class="progress-bar-container" style="width: 100%; background: #e2e8f0; border-radius: 4px; height: ${height}; overflow: hidden;">
                <div class="progress-bar-fill" style="width: ${percentage}%; background: ${color}; height: 100%; transition: width 0.3s ease;"></div>
            </div>
            ${showLabel ? `<div style="text-align: center; margin-top: 5px; font-size: 12px; color: #718096;">${percentage}%</div>` : ''}
        `;
    }
    
    return {
        injectHeader,
        getAccessiblePortals,
        TabManager,
        ModalManager,
        Toast,
        showSpinner,
        hideSpinner,
        renderTable,
        FormHelpers,
        renderStatusBadge,
        renderCard,
        renderStatCard,
        renderProgressBar
    };
})();

const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(style);
