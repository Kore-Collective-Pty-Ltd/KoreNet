import React, { useState, useEffect } from 'react';
import './VIPLogin.css';

interface VIPLoginProps {
  onLogin: (userData: any) => void;
}

const VIPLogin: React.FC<VIPLoginProps> = ({ onLogin }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // Complete a Microsoft 365 sign-in: the backend redirects back here with the minted
  // KoreNet session token in the URL fragment (fragments are never sent to servers or
  // written to access logs). Read it, hand it to the auth context, then clean the URL.
  useEffect(() => {
    const hash = window.location.hash;
    if (hash && hash.indexOf('m365_token=') !== -1) {
      const params = new URLSearchParams(hash.replace(/^#/, ''));
      const token = params.get('m365_token');
      const m365Email = params.get('m365_email') || '';
      const m365Error = params.get('m365_error');
      if (m365Error) {
        setError(decodeURIComponent(m365Error));
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
        return;
      }
      if (token) {
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
        onLogin({
          email: m365Email,
          username: m365Email.split('@')[0],
          token,
          isVIP: m365Email.endsWith('@korenet.vip'),
          permissions: [],
        });
      }
    }
  }, [onLogin]);

  const handleM365Login = () => {
    window.location.href = '/api/Auth/login/m365?returnUrl=' + encodeURIComponent(window.location.origin);
  };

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

        <div className="vip-divider"><span>or</span></div>

        <button
          type="button"
          className="m365-login-btn"
          onClick={handleM365Login}
        >
          <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 21 21" aria-hidden="true" width="18" height="18">
            <rect x="1" y="1" width="9" height="9" fill="#f25022" />
            <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
            <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
            <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
          </svg>
          Sign in with Microsoft
        </button>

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
