interface RuntimeConfig {
  apiBaseUrl?: string;
  consoleTier?: string;
  consoleDisplayName?: string;
  m365CertificationEnabled?: boolean;
  m365AuthEnabled?: boolean;
  mlPredictionsEndpoint: string;
  aiTriageEndpoint: string;
  nvidiaFoundryEndpoint: string;
  personasEndpoint: string;
  orchestrationEndpoint: string;
  healthCheckInterval: number;
  enableRealTimeUpdates: boolean;
  enableMLPredictions: boolean;
  enableAITriage: boolean;
  enableNVIDIAFoundry: boolean;
  enablePersonas: boolean;
  fallbackToMockData: boolean;
}

class ConfigService {
  private config: RuntimeConfig | null = null;
  private loading: boolean = false;
  private error: Error | null = null;

  async loadConfig(): Promise<RuntimeConfig> {
    if (this.config) {
      return this.config;
    }

    if (this.loading) {
      while (this.loading) {
        await new Promise(resolve => setTimeout(resolve, 100));
      }
      if (this.config) return this.config;
    }

    this.loading = true;
    try {
      const response = await fetch('/config.json', {
        cache: 'no-cache',
        headers: {
          'Cache-Control': 'no-cache',
          'Pragma': 'no-cache'
        }
      });

      if (!response.ok) {
        throw new Error(`Failed to load config: ${response.status}`);
      }

      this.config = await response.json();
      this.error = null;
      return this.config!;
    } catch (error) {
      this.error = error as Error;
      console.error('Failed to load runtime config:', error);
      
      this.config = {
        apiBaseUrl: 'https://api.korenet.cloud',
        consoleTier: 'primeval-grandmaster-omega-ultra-apex-sovereign-quantum-global-audit',
        consoleDisplayName: 'World Expert Enterprise Military Primeval Grandmaster Omega Ultra Apex Sovereign Quantum Global Audit',
        m365CertificationEnabled: true,
        m365AuthEnabled: true,
        mlPredictionsEndpoint: 'https://api.korenet.cloud/api/v1/admin/ml/predictions',
        aiTriageEndpoint: 'https://api.korenet.cloud/api/v1/admin/ai/triage',
        nvidiaFoundryEndpoint: 'https://korerouter.korenet.cloud/api/nvidia/foundry',
        personasEndpoint: 'https://korerouter.korenet.cloud/api/personas',
        orchestrationEndpoint: 'https://orchestration.korenet.cloud/api/orchestrate',
        healthCheckInterval: 30000,
        enableRealTimeUpdates: true,
        enableMLPredictions: true,
        enableAITriage: true,
        enableNVIDIAFoundry: true,
        enablePersonas: true,
        fallbackToMockData: false
      };
      return this.config;
    } finally {
      this.loading = false;
    }
  }

  getConfig(): RuntimeConfig | null {
    return this.config;
  }

  getError(): Error | null {
    return this.error;
  }
}

export const configService = new ConfigService();
export type { RuntimeConfig };
