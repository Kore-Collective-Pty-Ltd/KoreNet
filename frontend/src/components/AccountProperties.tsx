import React, { useState } from 'react';
import { accountService } from '../services/api';
import './AccountProperties.css';

interface AccountProperty {
  name: string;
  value: string;
  category: string;
}

interface AccountPropertiesResponse {
  status: string;
  source: string;
  authentication: string;
  timestamp: string;
  accountNumber: string;
  propertyCount: number;
  properties: AccountProperty[];
}

interface AccountPropertiesProps {
  user: {
    email: string;
    username: string;
    token: string;
    isVIP: boolean;
    permissions: string[];
  };
}

const AccountProperties: React.FC<AccountPropertiesProps> = ({ user }) => {
  const [accountNumber, setAccountNumber] = useState('');
  const [properties, setProperties] = useState<AccountProperty[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [lastLookup, setLastLookup] = useState('');

  const fetchProperties = async () => {
    if (!accountNumber.trim()) {
      setError('Please enter an account number');
      return;
    }

    setLoading(true);
    setError('');
    setProperties([]);

    try {
      const data = await accountService.getAccountProperties(accountNumber.trim(), user.token) as AccountPropertiesResponse;
      setProperties(data.properties);
      setLastLookup(data.accountNumber);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to fetch account properties';
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      fetchProperties();
    }
  };

  const groupedProperties = properties.reduce<Record<string, AccountProperty[]>>((acc, prop) => {
    if (!acc[prop.category]) {
      acc[prop.category] = [];
    }
    acc[prop.category].push(prop);
    return acc;
  }, {});

  const categories = Object.keys(groupedProperties);

  return (
    <div className="account-properties-container">
      <div className="account-properties-header">
        <div>
          <h2>Account Properties</h2>
          <p>Look up and view properties for a CoreLedger account</p>
        </div>
        {properties.length > 0 && (
          <div className="header-actions">
            <button onClick={fetchProperties} className="refresh-btn">
              Refresh
            </button>
          </div>
        )}
      </div>

      <div className="account-selector">
        <label>Account Number</label>
        <div className="selector-row">
          <input
            type="text"
            value={accountNumber}
            onChange={(e) => setAccountNumber(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Enter account number"
          />
          <button
            onClick={fetchProperties}
            disabled={loading || !accountNumber.trim()}
            className="lookup-btn"
          >
            {loading ? 'Loading...' : 'Lookup'}
          </button>
        </div>
      </div>

      {error && <div className="error-message">{error}</div>}

      {loading && (
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Fetching account properties...</p>
        </div>
      )}

      {!loading && properties.length > 0 && (
        <>
          <div className="properties-summary">
            <div className="summary-card">
              <span className="label">Account</span>
              <span className="value">{lastLookup}</span>
            </div>
            <div className="summary-card">
              <span className="label">Properties</span>
              <span className="value">{properties.length}</span>
            </div>
            <div className="summary-card">
              <span className="label">Categories</span>
              <span className="value">{categories.length}</span>
            </div>
          </div>

          <div className="properties-by-category">
            {categories.map((category) => (
              <div key={category} className="category-card">
                <h3>{category}</h3>
                <ul className="property-list">
                  {groupedProperties[category].map((prop) => (
                    <li key={prop.name} className="property-item">
                      <span className="property-name">{prop.name}</span>
                      <span className="property-value">{prop.value}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </>
      )}

      {!loading && properties.length === 0 && !error && lastLookup && (
        <div className="no-properties">
          <h3>No Properties Found</h3>
          <p>No properties were returned for account {lastLookup}.</p>
        </div>
      )}

      {!loading && properties.length === 0 && !error && !lastLookup && (
        <div className="no-properties">
          <h3>Enter an Account Number</h3>
          <p>Type an account number above and click Lookup to view its properties.</p>
        </div>
      )}
    </div>
  );
};

export default AccountProperties;
