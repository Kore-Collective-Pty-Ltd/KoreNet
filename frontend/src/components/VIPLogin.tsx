import React, { useEffect, useState } from 'react';
import { beginSignIn, consumeSignIn, isSignInReturn } from '../contexts/vipSession';
import './VIPLogin.css';

interface VIPLoginProps {
  onLogin: (userData: any) => void;
}

const VIPLogin: React.FC<VIPLoginProps> = ({ onLogin }) => {
  const [error, setError] = useState('');

  // Remove the m365_token fragment before rendering either success or error.
  useEffect(() => {
    if (!isSignInReturn(window.location)) return;
    const hash = window.location.hash;
    window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
    try {
      const { token, email } = consumeSignIn(hash, window.sessionStorage);
      onLogin({
        email,
        username: email.split('@')[0],
        token,
        isVIP: email.toLowerCase().endsWith('@korenet.cloud'),
        permissions: [],
      });
    } catch {
      setError('Microsoft 365 sign-in could not be completed. Try again in this tab.');
    }
  }, [onLogin]);

  const handleM365Login = () => {
    const authApi = process.env.REACT_APP_AUTH_API_URL || 'https://api.korenet.cloud';
    try {
      const returnUrl = beginSignIn(window.location.origin, window.sessionStorage);
      window.location.assign(
        `${authApi.replace(/\/$/, '')}/api/Auth/login/m365?returnUrl=${encodeURIComponent(returnUrl)}`
      );
    } catch {
      setError('Allow storage for this site and retry Microsoft 365 sign-in.');
    }
  };

  return (
    <div className="vip-login-container">
      <div className="vip-login-card">
        <div className="vip-header">
          <h2>KoreNet VIP Access</h2>
          <p>Sign in with your KoreNet Microsoft 365 Business account</p>
        </div>

        {error && <div className="error-message">{error}</div>}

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
          Sign in with Microsoft 365 Business
        </button>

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
