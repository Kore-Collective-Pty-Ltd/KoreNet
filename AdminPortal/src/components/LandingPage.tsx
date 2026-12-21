import React from 'react';
import { Shield, Users, Lock, Monitor, ArrowRight, Globe, Zap } from 'lucide-react';
import { Link } from 'react-router-dom';
import { SovereignTierBadge } from './SovereignTierBadge';
import { SOVEREIGN_TIER_LABEL } from '../constants/sovereignProfile';

export const LandingPage: React.FC = () => {
  const features = [
    {
      icon: <Users size={32} />,
      title: 'User Management',
      description: 'Comprehensive user administration with role-based access control and KoreNet.VIP registration'
    },
    {
      icon: <Lock size={32} />,
      title: 'Security Rights',
      description: 'Advanced security filtering with granular permissions and quantum-resistant authentication'
    },
    {
      icon: <Monitor size={32} />,
      title: 'System Monitoring',
      description: 'Real-time monitoring of all KoreNet services with AI-powered anomaly detection'
    },
    {
      icon: <Globe size={32} />,
      title: 'Multi-Domain Management',
      description: 'Unified control across all korenet.cloud subdomains and services'
    }
  ];

  const services = [
    'PayLockX Financial Management',
    'Sentinel Security Operations',
    'KoreVault Asset Management',
    'Tactical Vault Operations',
    'Autoboxx Protocol Monitoring',
    'Foundry Toolkit Model Management'
  ];

  return (
    <div className="landing-page">
      <div className="landing-hero">
        <div className="hero-content">
          <Shield className="hero-logo" size={80} />
          <h1>Welcome to Admin.korenet</h1>
          <p className="hero-subtitle">
            Unified Administration Portal for the Complete KoreNet Ecosystem
          </p>
          <p className="hero-tier"><SovereignTierBadge /></p>
          <p className="hero-description" style={{ fontSize: '0.9rem', opacity: 0.85 }}>{SOVEREIGN_TIER_LABEL}</p>
          <p className="hero-description">
            Secure, comprehensive management of all KoreNet services with advanced 
            security filtering, AI-powered insights, and quantum-resistant protection.
          </p>
          <Link to="/login" className="cta-button">
            Access Admin Portal
            <ArrowRight size={20} />
          </Link>
        </div>
      </div>

      <div className="landing-features">
        <div className="container">
          <h2>Comprehensive Administration</h2>
          <div className="features-grid">
            {features.map((feature, index) => (
              <div key={index} className="feature-card">
                <div className="feature-icon">
                  {feature.icon}
                </div>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="landing-services">
        <div className="container">
          <h2>Managed Services</h2>
          <div className="services-grid">
            {services.map((service, index) => (
              <div key={index} className="service-item">
                <Zap className="service-icon" size={20} />
                <span>{service}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="landing-security">
        <div className="container">
          <h2>Enterprise Security</h2>
          <div className="security-features">
            <div className="security-item">
              <Shield size={24} />
              <div>
                <h4>Quantum-Resistant Encryption</h4>
                <p>Future-proof security with Falcon-512 and hybrid cryptography</p>
              </div>
            </div>
            <div className="security-item">
              <Lock size={24} />
              <div>
                <h4>Multi-Factor Authentication</h4>
                <p>Advanced authentication with biometric and hardware token support</p>
              </div>
            </div>
            <div className="security-item">
              <Monitor size={24} />
              <div>
                <h4>Real-Time Monitoring</h4>
                <p>Continuous security monitoring with AI-powered threat detection</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="landing-footer">
        <div className="container">
          <p>&copy; 2024 KoreNet. All rights reserved.</p>
          <div className="footer-badges">
            <span className="badge">FIPS 140-3 Certified</span>
            <span className="badge">SOC 2 Type II</span>
            <span className="badge">ISO 27001</span>
          </div>
        </div>
      </div>
    </div>
  );
};
