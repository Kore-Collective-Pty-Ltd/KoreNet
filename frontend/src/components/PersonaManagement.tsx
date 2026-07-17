import React, { useState, useEffect } from 'react';
import './PersonaManagement.css';

interface Persona {
  name: string;
  description: string;
  model: string;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
  configuration: Record<string, any>;
  metrics: {
    totalInteractions: number;
    averageResponseTime: number;
    successRate: number;
    lastInteraction: string;
  };
}

interface PersonaManagementProps {
  user: {
    email: string;
    username: string;
    token: string;
    isVIP: boolean;
    permissions: string[];
  };
}

const PersonaManagement: React.FC<PersonaManagementProps> = ({ user }) => {
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedPersona, setSelectedPersona] = useState<Persona | null>(null);
  const [showCreatePersona, setShowCreatePersona] = useState(false);

  useEffect(() => {
    loadPersonas();
  }, [user.email]);

  const loadPersonas = async () => {
    try {
      setLoading(true);
      const response = await fetch('/api/persona', {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        setPersonas(data.personas || []);
      } else {
        throw new Error('Failed to load personas');
      }
    } catch (error) {
      setError('Failed to load personas');
      console.error('Error loading personas:', error);
    } finally {
      setLoading(false);
    }
  };

  const createPersona = async (personaData: any) => {
    try {
      const response = await fetch('/api/persona', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        },
        body: JSON.stringify(personaData)
      });

      if (response.ok) {
        await loadPersonas();
        setShowCreatePersona(false);
        return await response.json();
      } else {
        throw new Error('Failed to create persona');
      }
    } catch (error) {
      setError('Failed to create persona');
      console.error('Error creating persona:', error);
    }
  };

  const togglePersonaStatus = async (personaName: string, isActive: boolean) => {
    try {
      const endpoint = isActive ? 'deactivate' : 'activate';
      const response = await fetch(`/api/persona/${personaName}/${endpoint}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        }
      });

      if (response.ok) {
        await loadPersonas();
      } else {
        throw new Error(`Failed to ${endpoint} persona`);
      }
    } catch (error) {
      setError(`Failed to toggle persona status`);
      console.error('Error toggling persona status:', error);
    }
  };

  const deletePersona = async (personaName: string) => {
    try {
      const response = await fetch(`/api/persona/${personaName}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${user.token}`
        }
      });

      if (response.ok) {
        await loadPersonas();
        setSelectedPersona(null);
      } else {
        throw new Error('Failed to delete persona');
      }
    } catch (error) {
      setError('Failed to delete persona');
      console.error('Error deleting persona:', error);
    }
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading persona management...</p>
      </div>
    );
  }

  return (
    <div className="persona-management-container">
      <div className="persona-header">
        <h2>AI Persona Management</h2>
        <div className="persona-actions">
          <button 
            onClick={() => setShowCreatePersona(true)}
            className="create-persona-btn"
          >
            Create New Persona
          </button>
          <button 
            onClick={loadPersonas}
            className="refresh-btn"
          >
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="error-message">
          {error}
        </div>
      )}

      <div className="personas-grid">
        {personas.map((persona) => (
          <div 
            key={persona.name} 
            className={`persona-card ${persona.isActive ? 'active' : 'inactive'}`}
            onClick={() => setSelectedPersona(persona)}
          >
            <div className="persona-header-info">
              <h3>{persona.name}</h3>
              <span className={`persona-status ${persona.isActive ? 'active' : 'inactive'}`}>
                {persona.isActive ? 'Active' : 'Inactive'}
              </span>
            </div>
            
            <div className="persona-description">
              <p>{persona.description}</p>
            </div>

            <div className="persona-details">
              <div className="detail-item">
                <span>Model:</span>
                <span>{persona.model}</span>
              </div>
              <div className="detail-item">
                <span>Interactions:</span>
                <span>{persona.metrics.totalInteractions}</span>
              </div>
              <div className="detail-item">
                <span>Success Rate:</span>
                <span>{(persona.metrics.successRate * 100).toFixed(1)}%</span>
              </div>
            </div>

            <div className="persona-actions">
              <button 
                onClick={(e) => {
                  e.stopPropagation();
                  togglePersonaStatus(persona.name, persona.isActive);
                }}
                className={`toggle-btn ${persona.isActive ? 'deactivate' : 'activate'}`}
              >
                {persona.isActive ? 'Deactivate' : 'Activate'}
              </button>
              <button 
                onClick={(e) => {
                  e.stopPropagation();
                  deletePersona(persona.name);
                }}
                className="delete-btn"
              >
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>

      {personas.length === 0 && !loading && (
        <div className="no-personas">
          <h3>No Personas Found</h3>
          <p>Create your first AI persona to get started with persona management.</p>
          <button 
            onClick={() => setShowCreatePersona(true)}
            className="create-first-persona-btn"
          >
            Create Your First Persona
          </button>
        </div>
      )}

      {showCreatePersona && (
        <CreatePersonaModal 
          onClose={() => setShowCreatePersona(false)}
          onCreate={createPersona}
          user={user}
        />
      )}

      {selectedPersona && (
        <PersonaDetailModal 
          persona={selectedPersona}
          onClose={() => setSelectedPersona(null)}
          user={user}
        />
      )}
    </div>
  );
};

const CreatePersonaModal: React.FC<{
  onClose: () => void;
  onCreate: (data: any) => Promise<any>;
  user: any;
}> = ({ onClose, onCreate, user }) => {
  const [personaName, setPersonaName] = useState('');
  const [description, setDescription] = useState('');
  const [model, setModel] = useState('gpt-4o');
  const [loading, setLoading] = useState(false);

  const availableModels = [
    'gpt-4o', 'gpt-4o-mini', 'gpt-5', 'gpt-4.5-preview',
    'claude-3.5-sonnet', 'claude-3-opus', 'gemini-1.5-pro',
    'gemini-1.5-flash', 'world-class-expert', 'banking-specialist'
  ];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await onCreate({
        name: personaName,
        description,
        model,
        configuration: {}
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <div className="modal-header">
          <h3>Create New Persona</h3>
          <button onClick={onClose} className="close-btn">×</button>
        </div>
        
        <form onSubmit={handleSubmit} className="create-persona-form">
          <div className="form-group">
            <label>Persona Name</label>
            <input
              type="text"
              value={personaName}
              onChange={(e) => setPersonaName(e.target.value)}
              placeholder="e.g., Bryan Fury, Inspector Gadget"
              required
            />
          </div>
          
          <div className="form-group">
            <label>Description</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the persona's role and capabilities"
              rows={3}
              required
            />
          </div>
          
          <div className="form-group">
            <label>AI Model</label>
            <select
              value={model}
              onChange={(e) => setModel(e.target.value)}
              required
            >
              {availableModels.map(modelName => (
                <option key={modelName} value={modelName}>
                  {modelName}
                </option>
              ))}
            </select>
          </div>
          
          <div className="modal-actions">
            <button type="button" onClick={onClose} className="cancel-btn">
              Cancel
            </button>
            <button type="submit" disabled={loading} className="create-btn">
              {loading ? 'Creating...' : 'Create Persona'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

const PersonaDetailModal: React.FC<{
  persona: Persona;
  onClose: () => void;
  user: any;
}> = ({ persona, onClose, user }) => {
  return (
    <div className="modal-overlay">
      <div className="modal-content persona-detail-modal">
        <div className="modal-header">
          <h3>Persona Details: {persona.name}</h3>
          <button onClick={onClose} className="close-btn">×</button>
        </div>
        
        <div className="persona-detail-content">
          <div className="detail-section">
            <h4>Basic Information</h4>
            <div className="detail-grid">
              <div className="detail-item">
                <span>Name:</span>
                <span>{persona.name}</span>
              </div>
              <div className="detail-item">
                <span>Description:</span>
                <span>{persona.description}</span>
              </div>
              <div className="detail-item">
                <span>Model:</span>
                <span>{persona.model}</span>
              </div>
              <div className="detail-item">
                <span>Status:</span>
                <span className={persona.isActive ? 'active' : 'inactive'}>
                  {persona.isActive ? 'Active' : 'Inactive'}
                </span>
              </div>
            </div>
          </div>

          <div className="detail-section">
            <h4>Performance Metrics</h4>
            <div className="detail-grid">
              <div className="detail-item">
                <span>Total Interactions:</span>
                <span>{persona.metrics.totalInteractions}</span>
              </div>
              <div className="detail-item">
                <span>Average Response Time:</span>
                <span>{persona.metrics.averageResponseTime.toFixed(2)}ms</span>
              </div>
              <div className="detail-item">
                <span>Success Rate:</span>
                <span>{(persona.metrics.successRate * 100).toFixed(1)}%</span>
              </div>
              <div className="detail-item">
                <span>Last Interaction:</span>
                <span>{new Date(persona.metrics.lastInteraction).toLocaleString()}</span>
              </div>
            </div>
          </div>

          <div className="persona-actions">
            <button className="action-btn train-btn">Train Persona</button>
            <button className="action-btn metrics-btn">View Detailed Metrics</button>
            <button className="action-btn config-btn">Configure Settings</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default PersonaManagement;
