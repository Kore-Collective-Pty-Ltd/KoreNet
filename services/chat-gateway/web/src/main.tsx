import React from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { initAuth } from './auth';
import './styles.css';

const root = document.getElementById('root');
if (!root) throw new Error('root element missing');

initAuth()
  .then(() => {
    createRoot(root).render(
      <React.StrictMode>
        <App />
      </React.StrictMode>,
    );
  })
  .catch((error) => {
    createRoot(root).render(<div className="auth-bootstrap-error">Authentication unavailable: {String(error)}</div>);
  });
