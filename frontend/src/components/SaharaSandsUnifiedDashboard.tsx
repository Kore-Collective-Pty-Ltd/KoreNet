import React, { useState, useEffect } from 'react';

interface SaharaSystemStatus {
  saharaTradeX: {
    status: string;
    tokenizedResources: number;
    totalResourceValue: number;
    crossBorderPayments: number;
  };
  rrr: {
    status: string;
    goldTraceability: string;
    rrgtTokens: number;
    communityImpact: number;
  };
  ubw: {
    status: string;
    totalDistributed: number;
    defiPools: number;
    economicIndicators: {
      globalWealthIndex: number;
      resourceSustainability: number;
      economicEquality: number;
    };
  };
  sniffSniff: {
    status: string;
    globalNodes: number;
    anomaliesDetected: number;
    systemHealth: number;
  };
  legalOracle: {
    status: string;
    complianceRate: number;
    undrip: string;
    girc: string;
  };
  quantumSat: {
    status: string;
    satellites: number;
    tpsCapacity: number;
    quantumIntegrity: number;
  };
}

const SaharaSandsUnifiedDashboard: React.FC = () => {
  const [systemStatus, setSystemStatus] = useState<SaharaSystemStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState('overview');

  useEffect(() => {
    fetchSystemStatus();
    const interval = setInterval(fetchSystemStatus, 30000);
    return () => clearInterval(interval);
  }, []);

  const fetchSystemStatus = async () => {
    try {
      const [saharaResponse, rrrResponse, ubwResponse, sniffResponse, legalResponse, satResponse] = await Promise.all([
        fetch('/api/v1/sahara/status'),
        fetch('/api/v1/rrr/status'),
        fetch('/api/v1/ubw/status'),
        fetch('/api/v1/sniff-sniff/status'),
        fetch('/api/v1/legal-oracle/status'),
        fetch('/api/v1/quantum-sat/constellation-status')
      ]);

      const saharaData = await saharaResponse.json();
      const rrrData = await rrrResponse.json();
      const ubwData = await ubwResponse.json();
      const sniffData = await sniffResponse.json();
      const legalData = await legalResponse.json();
      const satData = await satResponse.json();

      setSystemStatus({
        saharaTradeX: {
          status: saharaData.sahara_sands_status || 'operational',
          tokenizedResources: saharaData.tokenized_resources || 0,
          totalResourceValue: saharaData.total_resource_value || 0,
          crossBorderPayments: saharaData.cross_border_payments || 0
        },
        rrr: {
          status: rrrData.rrr_system || 'operational',
          goldTraceability: rrrData.gold_traceability_engine || 'operational',
          rrgtTokens: rrrData.rrgt_tokenization || 0,
          communityImpact: rrrData.community_impact || 0
        },
        ubw: {
          status: ubwData.ubw_system || 'operational',
          totalDistributed: ubwData.economic_indicators?.total_distributed_wealth || 0,
          defiPools: ubwData.economic_indicators?.total_defi_liquidity || 0,
          economicIndicators: {
            globalWealthIndex: ubwData.economic_indicators?.global_wealth_index || 0.75,
            resourceSustainability: ubwData.economic_indicators?.resource_sustainability || 0.82,
            economicEquality: ubwData.economic_indicators?.economic_equality || 0.68
          }
        },
        sniffSniff: {
          status: sniffData.detector_status || 'operational',
          globalNodes: sniffData.global_light_nodes || 7700000000,
          anomaliesDetected: sniffData.anomalies_detected || 0,
          systemHealth: sniffData.system_health || 100
        },
        legalOracle: {
          status: legalData.legal_oracle_system || 'operational',
          complianceRate: legalData.compliance_dashboard?.compliance_rate || 0,
          undrip: legalData.undrip_compliance || 'active',
          girc: legalData.girc_standards || 'active'
        },
        quantumSat: {
          status: satData.constellation_status || 'operational',
          satellites: satData.total_satellites || 4,
          tpsCapacity: satData.total_tps_capacity || 200000,
          quantumIntegrity: satData.quantum_integrity || 100
        }
      });

      setLoading(false);
    } catch (err) {
      setError('Failed to fetch system status');
      setLoading(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'operational': return '#10b981';
      case 'active': return '#10b981';
      case 'warning': return '#f59e0b';
      case 'error': return '#ef4444';
      default: return '#6b7280';
    }
  };

  if (loading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '16rem' }}>
        <div style={{ 
          animation: 'spin 1s linear infinite',
          borderRadius: '50%',
          height: '8rem',
          width: '8rem',
          borderBottom: '2px solid #3b82f6'
        }}></div>
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ margin: '1rem', padding: '1rem', border: '1px solid #ef4444', borderRadius: '0.5rem' }}>
        <p>{error}</p>
      </div>
    );
  }

  return (
    <div style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <h1 style={{ fontSize: '1.875rem', fontWeight: 'bold' }}>Sahara Sands System Framework</h1>
        <div style={{ 
          border: '1px solid #d1d5db', 
          borderRadius: '0.375rem', 
          padding: '0.5rem 1rem',
          fontSize: '1.125rem'
        }}>
          🌍 Global Infrastructure Active
        </div>
      </div>

      <div style={{ 
        display: 'grid', 
        gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', 
        gap: '1.5rem' 
      }}>
        <div style={{ 
          border: '1px solid #e5e7eb', 
          borderRadius: '0.5rem', 
          padding: '1rem',
          backgroundColor: 'white'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <h3 style={{ fontSize: '0.875rem', fontWeight: '500' }}>SaharaTradeX Exchange</h3>
            <span>🪙</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ 
              width: '0.75rem', 
              height: '0.75rem', 
              borderRadius: '50%', 
              backgroundColor: getStatusColor(systemStatus?.saharaTradeX.status || '') 
            }}></div>
            <span style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              {systemStatus?.saharaTradeX.tokenizedResources}
            </span>
          </div>
          <p style={{ fontSize: '0.75rem', color: '#6b7280' }}>Tokenized Resources</p>
          <p style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>
            Value: ${systemStatus?.saharaTradeX.totalResourceValue?.toLocaleString()}
          </p>
        </div>

        <div style={{ 
          border: '1px solid #e5e7eb', 
          borderRadius: '0.5rem', 
          padding: '1rem',
          backgroundColor: 'white'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <h3 style={{ fontSize: '0.875rem', fontWeight: '500' }}>RRR Ecosystem</h3>
            <span>🛡️</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ 
              width: '0.75rem', 
              height: '0.75rem', 
              borderRadius: '50%', 
              backgroundColor: getStatusColor(systemStatus?.rrr.status || '') 
            }}></div>
            <span style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              {systemStatus?.rrr.rrgtTokens}
            </span>
          </div>
          <p style={{ fontSize: '0.75rem', color: '#6b7280' }}>RRGT Tokens</p>
          <p style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>
            Gold Traceability: {systemStatus?.rrr.goldTraceability}
          </p>
        </div>

        <div style={{ 
          border: '1px solid #e5e7eb', 
          borderRadius: '0.5rem', 
          padding: '1rem',
          backgroundColor: 'white'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <h3 style={{ fontSize: '0.875rem', fontWeight: '500' }}>UBW Engine</h3>
            <span>📈</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ 
              width: '0.75rem', 
              height: '0.75rem', 
              borderRadius: '50%', 
              backgroundColor: getStatusColor(systemStatus?.ubw.status || '') 
            }}></div>
            <span style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              ${systemStatus?.ubw.totalDistributed?.toLocaleString()}
            </span>
          </div>
          <p style={{ fontSize: '0.75rem', color: '#6b7280' }}>Wealth Distributed</p>
          <p style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>
            DeFi Pools: ${systemStatus?.ubw.defiPools?.toLocaleString()}
          </p>
        </div>

        <div style={{ 
          border: '1px solid #e5e7eb', 
          borderRadius: '0.5rem', 
          padding: '1rem',
          backgroundColor: 'white'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <h3 style={{ fontSize: '0.875rem', fontWeight: '500' }}>SNIFF SNIFF AI</h3>
            <span>👁️</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ 
              width: '0.75rem', 
              height: '0.75rem', 
              borderRadius: '50%', 
              backgroundColor: getStatusColor(systemStatus?.sniffSniff.status || '') 
            }}></div>
            <span style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              {(systemStatus?.sniffSniff.globalNodes || 0) / 1000000000}B
            </span>
          </div>
          <p style={{ fontSize: '0.75rem', color: '#6b7280' }}>Global Light Nodes</p>
          <p style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>
            Health: {systemStatus?.sniffSniff.systemHealth}%
          </p>
        </div>

        <div style={{ 
          border: '1px solid #e5e7eb', 
          borderRadius: '0.5rem', 
          padding: '1rem',
          backgroundColor: 'white'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <h3 style={{ fontSize: '0.875rem', fontWeight: '500' }}>Legal Oracle</h3>
            <span>⚖️</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ 
              width: '0.75rem', 
              height: '0.75rem', 
              borderRadius: '50%', 
              backgroundColor: getStatusColor(systemStatus?.legalOracle.status || '') 
            }}></div>
            <span style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              {Math.round((systemStatus?.legalOracle.complianceRate || 0) * 100)}%
            </span>
          </div>
          <p style={{ fontSize: '0.75rem', color: '#6b7280' }}>Compliance Rate</p>
          <p style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>
            UNDRIP: {systemStatus?.legalOracle.undrip}
          </p>
        </div>

        <div style={{ 
          border: '1px solid #e5e7eb', 
          borderRadius: '0.5rem', 
          padding: '1rem',
          backgroundColor: 'white'
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
            <h3 style={{ fontSize: '0.875rem', fontWeight: '500' }}>Quantum Satellites</h3>
            <span>🛰️</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <div style={{ 
              width: '0.75rem', 
              height: '0.75rem', 
              borderRadius: '50%', 
              backgroundColor: getStatusColor(systemStatus?.quantumSat.status || '') 
            }}></div>
            <span style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              {systemStatus?.quantumSat.satellites}
            </span>
          </div>
          <p style={{ fontSize: '0.75rem', color: '#6b7280' }}>Active Satellites</p>
          <p style={{ fontSize: '0.875rem', marginTop: '0.5rem' }}>
            TPS: {systemStatus?.quantumSat.tpsCapacity?.toLocaleString()}
          </p>
        </div>
      </div>

      <div style={{ marginTop: '2rem' }}>
        <div style={{ display: 'flex', gap: '1rem', marginBottom: '1rem' }}>
          <button 
            onClick={() => setActiveTab('overview')}
            style={{ 
              padding: '0.5rem 1rem', 
              border: activeTab === 'overview' ? '2px solid #3b82f6' : '1px solid #d1d5db',
              borderRadius: '0.375rem',
              backgroundColor: activeTab === 'overview' ? '#eff6ff' : 'white'
            }}
          >
            Overview
          </button>
          <button 
            onClick={() => setActiveTab('economic')}
            style={{ 
              padding: '0.5rem 1rem', 
              border: activeTab === 'economic' ? '2px solid #3b82f6' : '1px solid #d1d5db',
              borderRadius: '0.375rem',
              backgroundColor: activeTab === 'economic' ? '#eff6ff' : 'white'
            }}
          >
            Economic Indicators
          </button>
          <button 
            onClick={() => setActiveTab('compliance')}
            style={{ 
              padding: '0.5rem 1rem', 
              border: activeTab === 'compliance' ? '2px solid #3b82f6' : '1px solid #d1d5db',
              borderRadius: '0.375rem',
              backgroundColor: activeTab === 'compliance' ? '#eff6ff' : 'white'
            }}
          >
            Compliance
          </button>
          <button 
            onClick={() => setActiveTab('infrastructure')}
            style={{ 
              padding: '0.5rem 1rem', 
              border: activeTab === 'infrastructure' ? '2px solid #3b82f6' : '1px solid #d1d5db',
              borderRadius: '0.375rem',
              backgroundColor: activeTab === 'infrastructure' ? '#eff6ff' : 'white'
            }}
          >
            Infrastructure
          </button>
        </div>

        {activeTab === 'overview' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.5rem' }}>
              <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
                <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>Resource Sustainability</h3>
                <div style={{ 
                  width: '100%', 
                  height: '0.5rem', 
                  backgroundColor: '#e5e7eb', 
                  borderRadius: '0.25rem',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${(systemStatus?.ubw.economicIndicators.resourceSustainability || 0) * 100}%`,
                    height: '100%',
                    backgroundColor: '#10b981'
                  }}></div>
                </div>
                <p style={{ fontSize: '0.875rem', color: '#6b7280', marginTop: '0.5rem' }}>
                  {Math.round((systemStatus?.ubw.economicIndicators.resourceSustainability || 0) * 100)}% Sustainable
                </p>
              </div>

              <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
                <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>Economic Equality</h3>
                <div style={{ 
                  width: '100%', 
                  height: '0.5rem', 
                  backgroundColor: '#e5e7eb', 
                  borderRadius: '0.25rem',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${(systemStatus?.ubw.economicIndicators.economicEquality || 0) * 100}%`,
                    height: '100%',
                    backgroundColor: '#10b981'
                  }}></div>
                </div>
                <p style={{ fontSize: '0.875rem', color: '#6b7280', marginTop: '0.5rem' }}>
                  {Math.round((systemStatus?.ubw.economicIndicators.economicEquality || 0) * 100)}% Equal Distribution
                </p>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'economic' && (
          <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
            <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>Global Economic Indicators</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Global Wealth Index</span>
                  <span>{Math.round((systemStatus?.ubw.economicIndicators.globalWealthIndex || 0) * 100)}%</span>
                </div>
                <div style={{ 
                  width: '100%', 
                  height: '0.5rem', 
                  backgroundColor: '#e5e7eb', 
                  borderRadius: '0.25rem',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${(systemStatus?.ubw.economicIndicators.globalWealthIndex || 0) * 100}%`,
                    height: '100%',
                    backgroundColor: '#3b82f6'
                  }}></div>
                </div>
              </div>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Resource Sustainability</span>
                  <span>{Math.round((systemStatus?.ubw.economicIndicators.resourceSustainability || 0) * 100)}%</span>
                </div>
                <div style={{ 
                  width: '100%', 
                  height: '0.5rem', 
                  backgroundColor: '#e5e7eb', 
                  borderRadius: '0.25rem',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${(systemStatus?.ubw.economicIndicators.resourceSustainability || 0) * 100}%`,
                    height: '100%',
                    backgroundColor: '#10b981'
                  }}></div>
                </div>
              </div>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Economic Equality</span>
                  <span>{Math.round((systemStatus?.ubw.economicIndicators.economicEquality || 0) * 100)}%</span>
                </div>
                <div style={{ 
                  width: '100%', 
                  height: '0.5rem', 
                  backgroundColor: '#e5e7eb', 
                  borderRadius: '0.25rem',
                  overflow: 'hidden'
                }}>
                  <div style={{ 
                    width: `${(systemStatus?.ubw.economicIndicators.economicEquality || 0) * 100}%`,
                    height: '100%',
                    backgroundColor: '#f59e0b'
                  }}></div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'compliance' && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.5rem' }}>
            <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
              <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>UNDRIP Compliance</h3>
              <div style={{ 
                border: '1px solid #d1d5db', 
                borderRadius: '0.375rem', 
                padding: '0.25rem 0.5rem',
                marginBottom: '0.5rem',
                display: 'inline-block'
              }}>
                {systemStatus?.legalOracle.undrip}
              </div>
              <p style={{ fontSize: '0.875rem', color: '#6b7280' }}>
                UN Declaration on Rights of Indigenous Peoples compliance monitoring active
              </p>
            </div>

            <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
              <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>GIRC Standards</h3>
              <div style={{ 
                border: '1px solid #d1d5db', 
                borderRadius: '0.375rem', 
                padding: '0.25rem 0.5rem',
                marginBottom: '0.5rem',
                display: 'inline-block'
              }}>
                {systemStatus?.legalOracle.girc}
              </div>
              <p style={{ fontSize: '0.875rem', color: '#6b7280' }}>
                Global Indigenous Rights Compliance standards enforced
              </p>
            </div>
          </div>
        )}

        {activeTab === 'infrastructure' && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '1.5rem' }}>
            <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
              <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>Quantum Satellite Network</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>Active Satellites:</span>
                  <span>{systemStatus?.quantumSat.satellites}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>TPS Capacity:</span>
                  <span>{systemStatus?.quantumSat.tpsCapacity?.toLocaleString()}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>Quantum Integrity:</span>
                  <span>{systemStatus?.quantumSat.quantumIntegrity}%</span>
                </div>
              </div>
            </div>

            <div style={{ border: '1px solid #e5e7eb', borderRadius: '0.5rem', padding: '1rem' }}>
              <h3 style={{ fontSize: '1.125rem', fontWeight: '600', marginBottom: '1rem' }}>AI Monitoring Network</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>Global Nodes:</span>
                  <span>{(systemStatus?.sniffSniff.globalNodes || 0) / 1000000000}B</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>Anomalies Detected:</span>
                  <span>{systemStatus?.sniffSniff.anomaliesDetected}</span>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span>System Health:</span>
                  <span>{systemStatus?.sniffSniff.systemHealth}%</span>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default SaharaSandsUnifiedDashboard;
