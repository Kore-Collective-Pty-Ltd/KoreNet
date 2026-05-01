export const API_BASE_URL = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud/api';

export interface TransactionSearchFilters {
  status?: string;
  currency?: string;
  minAmount?: number;
  maxAmount?: number;
  fromDate?: string;
  toDate?: string;
  limit?: number;
  offset?: number;
}

export interface TransactionSearchResponse {
  total: number;
  offset: number;
  limit: number;
  count: number;
  transactions: Array<{
    id: string;
    paymentId?: string;
    uetr?: string;
    status?: string;
    amount: number;
    currency: string;
    glPosted?: boolean;
    customerName?: string;
    bankName?: string;
    bankSwift?: string;
    accountNumber?: string;
    vaultId?: string;
    settlementReference?: string;
    createdAt?: string;
    settledAt?: string;
    postedAt?: string;
  }>;
}

interface RequestOptions extends RequestInit {
  token?: string;
}

class APIService {
  private baseUrl: string;
  
  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  private async request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
    const { token, ...fetchOptions } = options;
    
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(fetchOptions.headers as Record<string, string>),
    };
    
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    
    try {
      const response = await fetch(`${this.baseUrl}${endpoint}`, {
        ...fetchOptions,
        headers,
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ error: 'Request failed' }));
        throw new Error(errorData.error || `HTTP ${response.status}: ${response.statusText}`);
      }
      
      return await response.json();
    } catch (error) {
      console.error(`API request failed: ${endpoint}`, error);
      throw error;
    }
  }

  async get<T>(endpoint: string, token?: string): Promise<T> {
    return this.request<T>(endpoint, { method: 'GET', token });
  }

  async post<T>(endpoint: string, data: any, token?: string): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: JSON.stringify(data),
      token,
    });
  }

  async put<T>(endpoint: string, data: any, token?: string): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PUT',
      body: JSON.stringify(data),
      token,
    });
  }

  async delete<T>(endpoint: string, token?: string): Promise<T> {
    return this.request<T>(endpoint, { method: 'DELETE', token });
  }
}

export const api = new APIService(API_BASE_URL);

export const vaultService = {
  getBalance: (vaultId: string, token: string) =>
    api.get(`/vault/${vaultId}/balance`, token),
  
  createVault: (data: any, token: string) =>
    api.post('/vault/create', data, token),
  
  getVaults: (token: string, userEmail?: string) =>
    api.get(`/vault/list${userEmail ? `?userEmail=${userEmail}` : ''}`, token),
  
  transferVaultToVault: (data: any, token: string) =>
    api.post('/transfer/vault-to-vault', data, token),
};

export const bondService = {
  getBonds: (token: string, userEmail?: string) =>
    api.get(`/bonds${userEmail ? `?userEmail=${userEmail}` : ''}`, token),
  
  callBond: (bondId: string, data: any, token: string) =>
    api.post(`/bonds/${bondId}/call`, data, token),
  
  claimBond: (bondId: string, data: any, token: string) =>
    api.post(`/bonds/${bondId}/claim`, data, token),
  
  issueBond: (data: any, token: string) =>
    api.post('/bonds/issue', data, token),
};

export const paymentService = {
  getCryptoWallets: (token: string, userEmail?: string) =>
    api.get(`/crypto/wallets${userEmail ? `?userEmail=${userEmail}` : ''}`, token),
  
  sendPayment: (data: any, token: string) =>
    api.post('/payments/send', data, token),
};

export const transactionService = {
  getTransactions: (token: string, filters?: TransactionSearchFilters) => {
    const params = new URLSearchParams();
    if (filters) {
      Object.keys(filters).forEach(key => {
        const value = filters[key as keyof TransactionSearchFilters];
        if (value !== undefined && value !== null && value !== '') {
          params.append(key, String(value));
        }
      });
    }
    const query = params.toString();
    return api.get<TransactionSearchResponse>(`/v1/transactions/search${query ? `?${query}` : ''}`, token);
  },
  
  getTransaction: (txId: string, token: string) =>
    api.get(`/transactions/${txId}`, token),
};

export const escrowService = {
  getEscrowLayers: (token: string) =>
    api.get('/escrow/layers', token),
  
  getLayerStatus: (layer: number, token: string) =>
    api.get(`/escrow/layer/${layer}/status`, token),
  
  executeEscrow: (data: any, token: string) =>
    api.post('/escrow/execute', data, token),
};

export const routerService = {
  getOptimalRoute: (data: any, token: string) =>
    api.post('/router/optimal-route', data, token),
  
  getAvailableRoutes: (data: any, token: string) =>
    api.post('/router/available-routes', data, token),
};

export const oracleService = {
  getPrices: (currencies: string[], token: string) =>
    api.post('/oracle/prices', { currencies }, token),
  
  getExchangeRate: (from: string, to: string, token: string) =>
    api.get(`/oracle/rate/${from}/${to}`, token),
};

export const koreIdService = {
  generateId: (type: string, token: string) =>
    api.post('/koreid/generate', { type }, token),
  
  validateId: (koreId: string, token: string) =>
    api.post('/koreid/validate', { koreId }, token),
};

export const validatorService = {
  getValidators: (token: string) =>
    api.get('/validators', token),
  
  getValidatorStatus: (network: string, token: string) =>
    api.get(`/validators/${network}/status`, token),
  
  validateTransaction: (network: string, txHash: string, token: string) =>
    api.post(`/validators/${network}/validate`, { txHash }, token),
};

export const gatewayService = {
  stripePayment: (data: any, token: string) =>
    api.post('/gateway/stripe/payment', data, token),
  
  wiseTransfer: (data: any, token: string) =>
    api.post('/gateway/wise/transfer', data, token),

  // Razorpay Payment Gateway
  razorpayCreateOrder: (data: any, token: string) =>
    api.post('/gateway/razorpay/order', data, token),

  razorpayVerifyPayment: (data: any, token: string) =>
    api.post('/gateway/razorpay/verify', data, token),

  razorpayRefund: (data: any, token: string) =>
    api.post('/gateway/razorpay/refund', data, token),

  razorpayGetPayment: (paymentId: string, token: string) =>
    api.get(`/gateway/razorpay/payment/${paymentId}`, token),

  razorpayHealth: (token: string) =>
    api.get('/gateway/razorpay/health', token),
};

export const accountService = {
  getAccounts: (token: string) =>
    api.get('/coreledger/accounts', token),

  getAccountByNumber: (accountNumber: string, token: string) =>
    api.get(`/coreledger/accounts/${accountNumber}`, token),

  getAccountProperties: (accountNumber: string, token: string) =>
    api.get(`/coreledger/accounts/${accountNumber}/properties`, token),
};

export const monitoringService = {
  getSystemStatus: (token: string) =>
    api.get('/monitoring/status', token),
  
  getMetrics: (token: string) =>
    api.get('/monitoring/metrics', token),
  
  getAlerts: (token: string) =>
    api.get('/monitoring/alerts', token),
};

export const bankOnboardingService = {
  listApplications: (token: string, status?: string, search?: string, page?: number) => {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (search) params.append('search', search);
    if (page) params.append('page', page.toString());
    return api.get<any>(`/bank-onboarding-admin/applications?${params.toString()}`, token);
  },

  getApplicationDetail: (applicationId: string, token: string) =>
    api.get<any>(`/bank-onboarding-admin/applications/${applicationId}`, token),

  reviewApplication: (applicationId: string, data: { action: string; notes: string }, token: string) =>
    api.post<any>(`/bank-onboarding-admin/applications/${applicationId}/review`, data, token),

  getAuditTrail: (applicationId: string, token: string) =>
    api.get<any>(`/bank-onboarding-admin/applications/${applicationId}/audit`, token),

  getMetrics: (token: string) =>
    api.get<any>('/bank-onboarding-admin/metrics', token),
};

export const partnerIntegrationService = {
  apply: (data: any) =>
    api.post<any>('/partner/apply', data),

  getStatus: (applicationId: string) =>
    api.get<any>(`/partner/status/${applicationId}`),

  verify: (applicationId: string) =>
    api.post<any>('/partner/verify', { applicationId }),

  listApplications: (token: string, status?: string, page?: number) => {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (page) params.append('page', page.toString());
    return api.get<any>(`/partner-admin/applications?${params.toString()}`, token);
  },

  getApplication: (applicationId: string, token: string) =>
    api.get<any>(`/partner-admin/applications/${applicationId}`, token),

  reviewApplication: (applicationId: string, data: { action: string; notes: string; requestedInfo?: string[] }, token: string) =>
    api.post<any>(`/partner-admin/applications/${applicationId}/review`, data, token),

  provisionPartner: (applicationId: string, token: string) =>
    api.post<any>(`/partner-admin/applications/${applicationId}/provision`, {}, token),

  listPartners: (token: string, status?: string, page?: number) => {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (page) params.append('page', page.toString());
    return api.get<any>(`/partner-admin/partners?${params.toString()}`, token);
  },

  getPartner: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}`, token),

  suspendPartner: (partnerId: string, reason: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/suspend`, { reason }, token),

  reactivatePartner: (partnerId: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/reactivate`, {}, token),

  getPartnerHealth: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/health`, token),

  getPartnerRisk: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/risk`, token),

  getPartnerMaturity: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/maturity`, token),

  getPartnerCompliance: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/compliance`, token),

  getPlatformReport: (token: string) =>
    api.get<any>('/partner-admin/platform/report', token),

  getPartnerPlatformReport: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/platform-report`, token),

  validatePlatformCompatibility: (partnerId: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/validate-platform`, {}, token),

  getPartnerPlatformRisk: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/risk-platforms`, token),

  getPlatformMetrics: (partnerId: string, token: string, platform?: string) => {
    const params = platform ? `?platform=${platform}` : '';
    return api.get<any>(`/partner-portal/${partnerId}/platform-metrics${params}`, token);
  },

  getPlatformCredentials: (partnerId: string, token: string) =>
    api.get<any>(`/partner-portal/${partnerId}/platform-credentials`, token),

  getDashboard: (partnerId: string, token: string) =>
    api.get<any>(`/partner-portal/${partnerId}/dashboard`, token),

  getIntegrations: (partnerId: string, token: string) =>
    api.get<any>(`/partner-portal/${partnerId}/integrations`, token),

  createIntegration: (partnerId: string, data: any, token: string) =>
    api.post<any>(`/partner-portal/${partnerId}/integrations`, data, token),

  testIntegration: (partnerId: string, integrationId: string, data: any, token: string) =>
    api.post<any>(`/partner-portal/${partnerId}/integrations/${integrationId}/test`, data, token),

  rotateCredential: (partnerId: string, credentialType: string, token: string) =>
    api.post<any>(`/partner-portal/${partnerId}/credentials/rotate`, { credentialType }, token),

  getMetrics: (partnerId: string, token: string) =>
    api.get<any>(`/partner-portal/${partnerId}/metrics`, token),

  getLogs: (partnerId: string, token: string, page?: number) =>
    api.get<any>(`/partner-portal/${partnerId}/logs?page=${page || 1}`, token),

  generateLickSignature: (partnerId: string, data: { lickVariant: string; data?: string; platform?: string }, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/lick/generate`, data, token),

  verifyLickSignature: (partnerId: string, data: { signature: string; lickVariant: string }, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/lick/verify`, data, token),

  generateBatchLick: (partnerId: string, data: { data?: string; platform?: string }, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/lick/batch`, data, token),

  getLickSignatures: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/lick/signatures`, token),

  runAllUvChecks: (partnerId: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/uv/run-all`, {}, token),

  runSingleUvCheck: (partnerId: string, uvVariant: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/uv/run-single`, { uvVariant }, token),

  getUvResults: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/uv/results`, token),

  getUvCompliance: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/uv/compliance`, token),

  runCrossIntegration: (partnerId: string, platform: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/cross-integration/run`, { platform }, token),

  getCrossIntegrationEvents: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/cross-integration/events`, token),

  initiateOrchestration: (partnerId: string, platform: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/orchestration/initiate`, { platform }, token),

  getOrchestrationStatus: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/orchestration/status`, token),

  advanceOrchestration: (partnerId: string, workflowId: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/orchestration/advance`, { workflowId }, token),

  getMonitoringDashboard: (token: string) =>
    api.get<any>('/partner-admin/monitoring/dashboard', token),

  getPartnerMonitoringMetrics: (partnerId: string, token: string) =>
    api.get<any>(`/partner-admin/partners/${partnerId}/monitoring/metrics`, token),

  getMonitoringAlerts: (token: string) =>
    api.get<any>('/partner-admin/monitoring/alerts', token),

  getMonitoringPipeline: (token: string) =>
    api.get<any>('/partner-admin/monitoring/pipeline', token),

  runValidationGate: (partnerId: string, token: string) =>
    api.post<any>(`/partner-admin/partners/${partnerId}/validation-gate`, {}, token),
};

export const entityIntegrationService = {
  apply: (data: any) =>
    api.post<any>('/entity/apply', data),

  getStatus: (applicationId: string) =>
    api.get<any>(`/entity/status/${applicationId}`),

  verify: (applicationId: string) =>
    api.post<any>('/entity/verify', { applicationId }),

  upload: (applicationId: string, file: File, documentType: string, token: string) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('documentType', documentType);
    return api.post<any>(`/entity/upload/${applicationId}`, formData, token);
  },

  listApplications: (token: string, status?: string, entityClass?: string, page?: number) => {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    if (entityClass) params.append('entityClass', entityClass);
    if (page) params.append('page', page.toString());
    return api.get<any>(`/entity/admin/applications?${params.toString()}`, token);
  },

  reviewApplication: (data: { applicationId: string; action: string; notes: string }, token: string) =>
    api.post<any>('/entity/admin/review', data, token),

  onboard: (applicationId: string, token: string) =>
    api.post<any>('/entity/onboard', { applicationId }, token),

  getEntity: (entityId: string, token: string) =>
    api.get<any>(`/entity/${entityId}`, token),

  getDirectory: (token: string) =>
    api.get<any>('/entity/directory', token),

  setupIntegration: (data: any, token: string) =>
    api.post<any>('/entity/admin/integration/setup', data, token),

  testIntegration: (data: { entityId: string; integrationId: string; testPayload?: string }, token: string) =>
    api.post<any>('/entity/admin/integration/test', data, token),

  getMonitoring: (entityId: string, token: string) =>
    api.get<any>(`/entity/admin/monitoring/${entityId}`, token),

  recordMetrics: (entityId: string, token: string) =>
    api.post<any>(`/entity/admin/monitoring/${entityId}/record`, {}, token),

  assessRisk: (entityId: string, token: string) =>
    api.post<any>(`/entity/admin/risk/${entityId}/assess`, {}, token),

  createPolicy: (data: any, token: string) =>
    api.post<any>('/entity/admin/governance/policy', data, token),

  getPolicies: (entityId: string, token: string) =>
    api.get<any>(`/entity/admin/governance/${entityId}/policies`, token),

  rotateCredential: (data: { entityId: string; credentialType: string }, token: string) =>
    api.post<any>('/entity/admin/credential/rotate', data, token),

  generateReport: (data: { entityId: string; reportType: string }, token: string) =>
    api.post<any>('/entity/admin/report', data, token),

  suspendEntity: (entityId: string, reason: string, token: string) =>
    api.post<any>(`/entity/admin/${entityId}/suspend`, { reason }, token),

  reactivateEntity: (entityId: string, token: string) =>
    api.post<any>(`/entity/admin/${entityId}/reactivate`, {}, token),
};

export const internationalReceptorsService = {
  getStatus: (token: string) =>
    api.get('/international-receptors/status', token),

  getPorts: (token: string) =>
    api.get('/international-receptors/ports', token),

  getRecentTransfers: (token: string) =>
    api.get('/international-receptors/transfers/recent', token),

  submitTransfer: (data: {
    senderBank: string;
    senderAccount: string;
    senderBic: string;
    beneficiaryName: string;
    beneficiaryBank: string;
    beneficiaryAccount: string;
    beneficiaryBic: string;
    amount: number;
    currency: string;
    rail: string;
    reference: string;
    purpose: string;
    settlement: string;
    uipTransmit: boolean;
    ssiConfirmed: boolean;
    complianceCleared: boolean;
  }, token: string) =>
    api.post('/international-receptors/transfer', data, token),

  getComplianceStatus: (token: string) =>
    api.get('/international-receptors/compliance', token),
};

export default api;
