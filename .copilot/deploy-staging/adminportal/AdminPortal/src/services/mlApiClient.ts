import { configService } from './configService';

const IS_PRODUCTION = import.meta.env.PROD;

interface MLPredictions {
  liquidityForecast: {
    next24h: string;
    confidence: number;
    trend: string;
  };
  fxExposure: {
    risk: string;
    hedgeRecommendation: string;
    confidence: number;
  };
  settlementReadiness: {
    status: string;
    predictedDelays: number;
    confidence: number;
  };
}

interface AITriage {
  incidentPrediction: {
    next1h: string;
    confidence: number;
    leadingIndicators: string[];
  };
  anomalyDetection: {
    detected: number;
    status: string;
    confidence: number;
  };
  capacityForecast: {
    status: string;
    utilizationTrend: string;
    confidence: number;
  };
  autoRemediation: {
    enabled: boolean;
    actionsAvailable: number;
    lastAction: string;
  };
  services?: Array<{
    name: string;
    status: 'healthy' | 'warning' | 'critical' | 'offline';
  }>;
}

class MLApiClient {
  private abortController: AbortController | null = null;

  async getMLPredictions(): Promise<MLPredictions> {
    const config = await configService.loadConfig();
    
    if (!config.enableMLPredictions) {
      throw new Error('ML Predictions disabled in config');
    }

    if (this.abortController) {
      this.abortController.abort();
    }
    this.abortController = new AbortController();

    try {
      const response = await fetch(config.mlPredictionsEndpoint, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        signal: this.abortController.signal,
        credentials: 'omit' // Don't send credentials for cross-origin
      });

      if (!response.ok) {
        throw new Error(`ML API error: ${response.status} ${response.statusText}`);
      }

      const data = await response.json();
      return this.mapMLResponse(data);
    } catch (error: any) {
      if (error.name === 'AbortError') {
        throw new Error('Request cancelled');
      }
      
      console.error('ML Predictions API error:', error);
      
      if (config.fallbackToMockData) {
        return this.getMockMLPredictions();
      }
      
      throw error;
    }
  }

  async getAITriage(_services?: string[]): Promise<AITriage> {
    const config = await configService.loadConfig();
    
    if (!config.enableAITriage) {
      throw new Error('AI Triage disabled in config');
    }

    if (this.abortController) {
      this.abortController.abort();
    }
    this.abortController = new AbortController();

    try {
      const response = await fetch(config.aiTriageEndpoint, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        signal: this.abortController.signal,
        credentials: 'omit'
      });

      if (!response.ok) {
        throw new Error(`AI Triage API error: ${response.status} ${response.statusText}`);
      }

      const data = await response.json();
      return this.mapAITriageResponse(data);
    } catch (error: any) {
      if (error.name === 'AbortError') {
        throw new Error('Request cancelled');
      }
      
      console.error('AI Triage API error:', error);
      
      if (config.fallbackToMockData) {
        return this.getMockAITriage();
      }
      
      throw error;
    }
  }

  async executeRunbook(action: string): Promise<{ success: boolean; message: string }> {
    const config = await configService.loadConfig();

    try {
      const response = await fetch(config.orchestrationEndpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        body: JSON.stringify({
          action: 'runbook',
          runbook: action,
          timestamp: new Date().toISOString()
        }),
        credentials: 'omit'
      });

      if (!response.ok) {
        throw new Error(`Orchestration API error: ${response.status}`);
      }

      const data = await response.json();
      return {
        success: true,
        message: data.message || `Runbook ${action} executed successfully`
      };
    } catch (error) {
      console.error('Runbook execution error:', error);
      return {
        success: false,
        message: `Failed to execute runbook: ${error}`
      };
    }
  }

  private mapMLResponse(data: any): MLPredictions {
    return {
      liquidityForecast: {
        next24h: data.liquidityForecast?.next24h || data.liquidity?.forecast || 'Unknown',
        confidence: data.liquidityForecast?.confidence || data.liquidity?.confidence || 0,
        trend: data.liquidityForecast?.trend || data.liquidity?.trend || 'unknown'
      },
      fxExposure: {
        risk: data.fxExposure?.risk || data.fx?.risk || 'Unknown',
        hedgeRecommendation: data.fxExposure?.hedgeRecommendation || data.fx?.recommendation || 'No recommendation',
        confidence: data.fxExposure?.confidence || data.fx?.confidence || 0
      },
      settlementReadiness: {
        status: data.settlementReadiness?.status || data.settlement?.status || 'Unknown',
        predictedDelays: data.settlementReadiness?.predictedDelays || data.settlement?.delays || 0,
        confidence: data.settlementReadiness?.confidence || data.settlement?.confidence || 0
      }
    };
  }

  private mapAITriageResponse(data: any): AITriage {
    return {
      incidentPrediction: {
        next1h: data.incidentPrediction?.next1h || data.incidents?.prediction || 'Unknown',
        confidence: data.incidentPrediction?.confidence || data.incidents?.confidence || 0,
        leadingIndicators: data.incidentPrediction?.leadingIndicators || data.incidents?.indicators || []
      },
      anomalyDetection: {
        detected: data.anomalyDetection?.detected || data.anomalies?.count || 0,
        status: data.anomalyDetection?.status || data.anomalies?.status || 'Unknown',
        confidence: data.anomalyDetection?.confidence || data.anomalies?.confidence || 0
      },
      capacityForecast: {
        status: data.capacityForecast?.status || data.capacity?.status || 'Unknown',
        utilizationTrend: data.capacityForecast?.utilizationTrend || data.capacity?.trend || 'Unknown',
        confidence: data.capacityForecast?.confidence || data.capacity?.confidence || 0
      },
      autoRemediation: {
        enabled: data.autoRemediation?.enabled || data.remediation?.enabled || false,
        actionsAvailable: data.autoRemediation?.actionsAvailable || data.remediation?.actions || 0,
        lastAction: data.autoRemediation?.lastAction || data.remediation?.last || 'None'
      },
      services: Array.isArray(data.services)
        ? data.services.map((service: any) => ({
            name: service.name || 'unknown',
            status: service.status || 'healthy',
          }))
        : undefined
    };
  }

  private getMockMLPredictions(): MLPredictions {
    // PRODUCTION: Mock data fallback - only used when fallbackToMockData is true (disabled in production)
    // This method should never be called in production as fallbackToMockData defaults to false
    if (IS_PRODUCTION) {
      throw new Error('Mock ML predictions are not allowed in production. Configure a real ML endpoint.');
    }
    return {
      liquidityForecast: {
        next24h: 'Stable',
        confidence: 94.2,
        trend: 'positive'
      },
      fxExposure: {
        risk: 'Low',
        hedgeRecommendation: 'Maintain current positions',
        confidence: 91.8
      },
      settlementReadiness: {
        status: 'Ready',
        predictedDelays: 0,
        confidence: 97.5
      }
    };
  }

  private getMockAITriage(): AITriage {
    // PRODUCTION: Mock data fallback - only used when fallbackToMockData is true (disabled in production)
    // This method should never be called in production as fallbackToMockData defaults to false
    if (IS_PRODUCTION) {
      throw new Error('Mock AI triage data is not allowed in production. Configure a real AI triage endpoint.');
    }
    return {
      incidentPrediction: {
        next1h: 'No incidents predicted',
        confidence: 96.7,
        leadingIndicators: []
      },
      anomalyDetection: {
        detected: 0,
        status: 'Normal',
        confidence: 98.3
      },
      capacityForecast: {
        status: 'Healthy',
        utilizationTrend: 'Stable',
        confidence: 94.1
      },
      autoRemediation: {
        enabled: true,
        actionsAvailable: 12,
        lastAction: 'None'
      },
      services: undefined
    };
  }
}

export const mlApiClient = new MLApiClient();
export type { MLPredictions, AITriage };
