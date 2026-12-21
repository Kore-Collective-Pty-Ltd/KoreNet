/**
 * onboardingClient — typed client for the Universal Onboarding Module API.
 * Covers the command centre, discovery wizard, lifecycle events and
 * execution plans surfaces. Base URL: VITE_ONBOARDING_API_BASE_URL.
 * Every request carries X-Kore-Actor for the module's audit fabric.
 */
import axios, { AxiosInstance } from 'axios';

export interface CommandCentreSummary {
  total: number;
  byState: Record<string, number>;
  byKind: Record<string, number>;
  pendingApprovals: number;
  drifted: number;
  generatedAt?: string;
}

export interface DriftEntry {
  manifestId: string;
  onboardingId: string;
  driftType: string;
  severity: string;
  detectedAt: string;
}

export interface LifecycleEvent {
  eventId: number;
  eventType: string;
  aggregateId: string;
  correlationId: string;
  occurredAt: string;
  published: boolean;
}

export interface ExecutionPlanStep {
  stepId: string;
  seq: number;
  kind: string;
  name: string;
  state: string;
  evidenceRef?: string;
}

export interface ExecutionPlan {
  planId: string;
  onboardingId: string;
  mode: string;
  state: string;
  steps: ExecutionPlanStep[];
}

export interface DiscoveryQuestion {
  key: string;
  label: string;
  kind: string;
  options?: string[];
  required: boolean;
}

export interface IntegrationGatewayStatus {
  gateway: string;
  configured: boolean;
  baseUrl?: string;
  behavior: string;
}

class OnboardingClient {
  private http: AxiosInstance;

  constructor() {
    this.http = axios.create({
      baseURL: import.meta.env.VITE_ONBOARDING_API_BASE_URL || '/onboarding',
      timeout: 15000,
    });
  }

  setActor(actor: string) {
    this.http.defaults.headers.common['X-Kore-Actor'] = actor;
  }

  // command centre
  async superadmin(): Promise<CommandCentreSummary> {
    return (await this.http.get('/api/command-centre/superadmin')).data;
  }
  async tenant(tenantId: string): Promise<CommandCentreSummary> {
    return (await this.http.get(`/api/command-centre/tenant/${tenantId}`)).data;
  }
  async failures(): Promise<unknown> {
    return (await this.http.get('/api/command-centre/failures')).data;
  }
  async driftBoard(): Promise<DriftEntry[] | unknown> {
    return (await this.http.get('/api/command-centre/drift-board')).data;
  }

  // lifecycle events
  async events(limit = 50): Promise<LifecycleEvent[] | unknown> {
    return (await this.http.get('/api/lifecycle-events', { params: { limit } })).data;
  }
  async pendingCount(): Promise<number | { pending: number }> {
    return (await this.http.get('/api/lifecycle-events/pending/count')).data;
  }

  // discovery wizard
  async questions(): Promise<DiscoveryQuestion[] | unknown> {
    return (await this.http.get('/api/discovery/questions')).data;
  }
  async accept(answers: Record<string, unknown>): Promise<unknown> {
    return (await this.http.post('/api/discovery/accept', { answers })).data;
  }
  async customise(answers: Record<string, unknown>): Promise<unknown> {
    return (await this.http.post('/api/discovery/customise', { answers })).data;
  }
  async compare(templateKeys: string[]): Promise<unknown> {
    return (await this.http.post('/api/discovery/compare', { templateKeys })).data;
  }
  async hooks(): Promise<unknown> {
    return (await this.http.get('/api/discovery/hooks')).data;
  }

  // execution plans
  async plansFor(onboardingId: string): Promise<ExecutionPlan[] | unknown> {
    return (await this.http.get(`/api/execution-plans/onboarding/${onboardingId}`)).data;
  }
  async plan(planId: string): Promise<ExecutionPlan> {
    return (await this.http.get(`/api/execution-plans/${planId}`)).data;
  }
  async approvePlan(planId: string): Promise<unknown> {
    return (await this.http.post(`/api/execution-plans/${planId}/approve`)).data;
  }
  async advancePlan(planId: string, outcome: 'COMPLETED' | 'FAILED' | 'SKIPPED',
                    evidenceRef?: string): Promise<unknown> {
    return (await this.http.post(`/api/execution-plans/${planId}/advance`,
      { outcome, evidenceRef })).data;
  }

  // integrations
  async integrationStatus(): Promise<{ estate: string; gateways: IntegrationGatewayStatus[] }> {
    return (await this.http.get('/api/integrations/status')).data;
  }
}

export const onboardingClient = new OnboardingClient();
