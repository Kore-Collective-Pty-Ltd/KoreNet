import React, { useState } from 'react';
import './VIPLogin.css';

interface VIPLoginProps {
  onLogin: (userData: any) => void;
}

const VIPLogin: React.FC<VIPLoginProps> = ({ onLogin }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      const response = await fetch('/api/onboarding/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          email,
          password,
        }),
      });

      if (response.ok) {
        const userData = await response.json();
        
        const isVIP = email.endsWith('@korenet.vip');
        
        onLogin({
          email: userData.email,
          username: userData.username,
          token: userData.token,
          isVIP,
          permissions: userData.permissions || []
        });
      } else {
        const errorData = await response.json();
        setError(errorData.error || 'Login failed');
      }
    } catch (error) {
      setError('Network error. Please try again.');
      console.error('Login error:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleVIPQuickLogin = () => {
    setEmail('eddy@korenet.vip');
    setPassword('B0zzwell');
  };

  return (
    <div className="vip-login-container">
      <div className="vip-login-card">
        <div className="vip-header">
          <h2>KoreNet VIP Access</h2>
          <p>Secure vault management for VIP users</p>
        </div>

        <form onSubmit={handleSubmit} className="vip-login-form">
          <div className="form-group">
            <label htmlFor="email">VIP Email</label>
            <input
              type="email"
              id="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="user@korenet.vip"
              required
              className="vip-input"
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Password</label>
            <input
              type="password"
              id="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
              required
              className="vip-input"
            />
          </div>

          {error && (
            <div className="error-message">
              {error}
            </div>
          )}

          <button 
            type="submit" 
            disabled={loading}
            className="vip-login-btn"
          >
            {loading ? 'Authenticating...' : 'VIP Login'}
          </button>
        </form>

        <div className="quick-access">
          <button 
            onClick={handleVIPQuickLogin}
            className="quick-login-btn"
          >
            Quick Login (Eddy VIP)
          </button>
        </div>

        <div className="vip-features">
          <h3>VIP Features</h3>
          <ul>
            <li>Callable vault management with insurance</li>
            <li>Multi-signature approval workflows</li>
            <li>Real-time vault monitoring</li>
            <li>Sovereign surety bond management</li>
            <li>High-value transfer capabilities</li>
          </ul>
        </div>
      </div>
    </div>
  );
};

export default VIPLogin;
