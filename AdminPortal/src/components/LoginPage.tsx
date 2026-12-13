import React, { useEffect, useState } from 'react';
import { Shield, Lock, User, Eye, EyeOff } from 'lucide-react';
import { configService } from '../services/configService';

interface LoginPageProps {
  onLogin: (credentials: { username: string; password: string }) => Promise<{ success: boolean; error?: string }>;
}

export const LoginPage: React.FC<LoginPageProps> = ({ onLogin }) => {
  const [credentials, setCredentials] = useState({
    username: '',
    password: ''
  });
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [m365Enabled, setM365Enabled] = useState(true);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const err = params.get('error');
    if (err) setError(decodeURIComponent(err.replace(/\+/g, ' ')));

    Promise.all([
      configService.loadConfig(),
      fetch('/auth/status', { credentials: 'include' }).then(r => r.ok ? r.json() : null).catch(() => null),
    ]).then(([cfg, status]) => {
      const configOk = cfg.m365AuthEnabled !== false;
      const statusOk = status?.m365_configured !== false;
      setM365Enabled(configOk && statusOk);
    }).catch(() => setM365Enabled(true));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError('');

    const result = await onLogin(credentials);
    
    if (!result.success) {
      setError(result.error || 'Login failed');
    }
    
    setIsLoading(false);
  };

  const nextPath = new URLSearchParams(window.location.search).get('next') || '/dashboard';
  const m365Href = `/auth/login/m365?next=${encodeURIComponent(nextPath)}`;

  return (
    <div className="login-page">
      <div className="login-container">
        <div className="login-header">
          <Shield className="login-logo" size={48} />
          <h1>Admin.korenet</h1>
          <p>Unified Administration Portal</p>
        </div>

        {m365Enabled && (
          <>
            <a href={m365Href} className="login-button login-button-m365">
              Sign in with Microsoft 365
            </a>
            <a href={`${m365Href}&switch=1`} className="login-button login-button-m365">
              Use a different Microsoft account
            </a>
            <div className="login-divider"><span>or use KoreNet credentials</span></div>
          </>
        )}

        <form onSubmit={handleSubmit} className="login-form">
          <div className="form-group">
            <label htmlFor="username">
              <User size={20} />
              Username
            </label>
            <input
              id="username"
              type="text"
              value={credentials.username}
              onChange={(e) => setCredentials(prev => ({ ...prev, username: e.target.value }))}
              placeholder="Enter your username"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">
              <Lock size={20} />
              Password
            </label>
            <div className="password-input">
              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                value={credentials.password}
                onChange={(e) => setCredentials(prev => ({ ...prev, password: e.target.value }))}
                placeholder="Enter your password"
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword ? <EyeOff size={20} /> : <Eye size={20} />}
              </button>
            </div>
          </div>

          {error && (
            <div className="error-message">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="login-button"
            disabled={isLoading || !credentials.username || !credentials.password}
          >
            {isLoading ? 'Authenticating...' : 'Sign In'}
          </button>
        </form>

        <div className="login-footer">
          <p>Secure access to KoreNet administration</p>
          <div className="security-badges">
            <span className="badge">🔒 FIPS 140-3</span>
            <span className="badge">🛡️ Quantum-Resistant</span>
            <span className="badge">☁️ Microsoft 365 SSO</span>
          </div>
        </div>
      </div>
    </div>
  );
};
