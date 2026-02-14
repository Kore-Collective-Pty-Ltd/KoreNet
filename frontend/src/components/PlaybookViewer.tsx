import React, { useState, useEffect, useCallback } from 'react';
import './PlaybookViewer.css';

interface PlaybookDoc {
  documentId: string;
  slug: string;
  title: string;
  content: string;
  contentHash: string;
  version: number;
  status: string;
  category: string;
  tags: string;
  lastSyncedAt: string | null;
  updatedAt: string;
  createdAt: string;
}

interface PlaybookVersionEntry {
  version: number;
  contentHash: string;
  status: string;
  updatedAt: string;
  changeReason: string;
}

interface PlaybookAuditEntry {
  auditId: string;
  action: string;
  actorId: string;
  actorType: string;
  version: number;
  contentHash: string;
  details: string;
  timestamp: string;
}

interface SearchResult {
  slug: string;
  title: string;
  snippet: string;
  version: number;
  category: string;
}

interface PlaybookViewerProps {
  user: { token: string; username: string };
}

const API_BASE = process.env.REACT_APP_API_URL || '';

const SECTIONS = [
  { id: '1-onboarding-flows', label: 'Onboarding Flows' },
  { id: '2-rails-assimilation', label: 'Rails Assimilation' },
  { id: '3-credential-policies', label: 'Credential Policies' },
  { id: '4-monitoring', label: 'Monitoring' },
  { id: '5-modules', label: 'Modules' },
  { id: '6-reporting', label: 'Reporting' },
  { id: '7-validation', label: 'Validation' },
  { id: '8-maturity-scoring', label: 'Maturity Scoring' },
  { id: '9-architecture-diagrams', label: 'Diagrams' },
  { id: '10-security-model', label: 'Security Model' },
  { id: '11-go-live-gates', label: 'Go-Live Gates' },
];

function renderMarkdown(md: string): string {
  let html = md;
  html = html.replace(/^### (.+)$/gm, '<h3 id="$1">$1</h3>');
  html = html.replace(/^## (\d+)\. (.+)$/gm, (_m: string, num: string, title: string) => {
    const id = `${num}-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-$/, '')}`;
    return `<h2 id="${id}">${num}. ${title}</h2>`;
  });
  html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
  html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');
  html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
  html = html.replace(/^---$/gm, '<hr/>');
  html = html.replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>');

  const lines = html.split('\n');
  let result: string[] = [];
  let inTable = false;
  let tableRows: string[] = [];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.trim().startsWith('|') && line.trim().endsWith('|')) {
      if (!inTable) {
        inTable = true;
        tableRows = [];
      }
      tableRows.push(line);
    } else {
      if (inTable) {
        result.push(renderTable(tableRows));
        inTable = false;
        tableRows = [];
      }
      result.push(line);
    }
  }
  if (inTable) {
    result.push(renderTable(tableRows));
  }

  return result.join('\n');
}

function renderTable(rows: string[]): string {
  if (rows.length < 2) return rows.join('\n');
  const headerCells = rows[0].split('|').filter(c => c.trim()).map(c => c.trim());
  const dataRows = rows.slice(2);
  let html = '<table><thead><tr>';
  headerCells.forEach(cell => { html += `<th>${cell}</th>`; });
  html += '</tr></thead><tbody>';
  dataRows.forEach(row => {
    const cells = row.split('|').filter(c => c.trim()).map(c => c.trim());
    html += '<tr>';
    cells.forEach(cell => { html += `<td>${cell}</td>`; });
    html += '</tr>';
  });
  html += '</tbody></table>';
  return html;
}

const PlaybookViewer: React.FC<PlaybookViewerProps> = ({ user }) => {
  const [activeTab, setActiveTab] = useState<'content' | 'versions' | 'audit'>('content');
  const [playbook, setPlaybook] = useState<PlaybookDoc | null>(null);
  const [versions, setVersions] = useState<PlaybookVersionEntry[]>([]);
  const [auditLog, setAuditLog] = useState<PlaybookAuditEntry[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState('');

  const slug = 'kore-bank-playbook';

  const fetchPlaybook = useCallback(async () => {
    try {
      setLoading(true);
      const res = await fetch(`${API_BASE}/api/playbook/${slug}`, {
        headers: { Authorization: `Bearer ${user.token}` },
      });
      if (res.ok) {
        const data: PlaybookDoc = await res.json();
        setPlaybook(data);
      } else {
        const fallbackRes = await fetch('/docs/playbooks/kore-bank-playbook.md');
        if (fallbackRes.ok) {
          const content = await fallbackRes.text();
          setPlaybook({
            documentId: 'local',
            slug,
            title: 'Kore Bank Onboarding & Platform Operations Playbook',
            content,
            contentHash: '',
            version: 1,
            status: 'published',
            category: 'operations',
            tags: '[]',
            lastSyncedAt: new Date().toISOString(),
            updatedAt: new Date().toISOString(),
            createdAt: new Date().toISOString(),
          });
        } else {
          setError('Playbook not available. Trigger a sync to load from system.');
        }
      }
    } catch {
      setError('Failed to load playbook. API may be unavailable.');
    } finally {
      setLoading(false);
    }
  }, [user.token]);

  const fetchVersions = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/playbook/${slug}/versions`, {
        headers: { Authorization: `Bearer ${user.token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setVersions(data.versions || []);
      }
    } catch {
      setVersions([{
        version: 1,
        contentHash: playbook?.contentHash || '',
        status: 'published',
        updatedAt: new Date().toISOString(),
        changeReason: 'Initial version',
      }]);
    }
  }, [user.token, playbook?.contentHash]);

  const fetchAudit = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/api/playbook/${slug}/audit`, {
        headers: { Authorization: `Bearer ${user.token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setAuditLog(data.entries || []);
      }
    } catch {
      setAuditLog([]);
    }
  }, [user.token]);

  useEffect(() => {
    fetchPlaybook();
  }, [fetchPlaybook]);

  useEffect(() => {
    if (activeTab === 'versions') fetchVersions();
    if (activeTab === 'audit') fetchAudit();
  }, [activeTab, fetchVersions, fetchAudit]);

  const handleSearch = async () => {
    if (!searchQuery.trim()) {
      setSearchResults([]);
      setIsSearching(false);
      return;
    }
    setIsSearching(true);
    try {
      const res = await fetch(`${API_BASE}/api/playbook/search?q=${encodeURIComponent(searchQuery)}`, {
        headers: { Authorization: `Bearer ${user.token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setSearchResults(data.results || []);
      } else {
        if (playbook?.content) {
          const query = searchQuery.toLowerCase();
          const lines = playbook.content.split('\n');
          const matches: SearchResult[] = [];
          for (let i = 0; i < lines.length; i++) {
            if (lines[i].toLowerCase().includes(query)) {
              const start = Math.max(0, i - 1);
              const end = Math.min(lines.length, i + 2);
              matches.push({
                slug,
                title: `Line ${i + 1}`,
                snippet: lines.slice(start, end).join('\n').substring(0, 200),
                version: playbook.version,
                category: 'content',
              });
              if (matches.length >= 20) break;
            }
          }
          setSearchResults(matches);
        }
      }
    } catch {
      if (playbook?.content) {
        const query = searchQuery.toLowerCase();
        const lines = playbook.content.split('\n');
        const matches: SearchResult[] = [];
        for (let i = 0; i < lines.length; i++) {
          if (lines[i].toLowerCase().includes(query)) {
            matches.push({
              slug,
              title: `Line ${i + 1}`,
              snippet: lines[i].substring(0, 200),
              version: playbook.version,
              category: 'content',
            });
            if (matches.length >= 20) break;
          }
        }
        setSearchResults(matches);
      }
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await fetch(`${API_BASE}/api/playbook/sync`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${user.token}` },
      });
      if (res.ok) {
        await fetchPlaybook();
      }
    } catch {
      setError('Sync failed. API may be unavailable.');
    } finally {
      setSyncing(false);
    }
  };

  const handleSearchKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') handleSearch();
  };

  const clearSearch = () => {
    setSearchQuery('');
    setSearchResults([]);
    setIsSearching(false);
  };

  return (
    <div className="playbook-viewer">
      <div className="playbook-header">
        <h1>Operations Playbook</h1>
        <div className="playbook-header-actions">
          <div className="playbook-search">
            <span className="playbook-search-icon">&#128269;</span>
            <input
              type="text"
              placeholder="Search playbook..."
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              onKeyDown={handleSearchKeyDown}
            />
          </div>
          <button
            className="playbook-sync-btn"
            onClick={handleSync}
            disabled={syncing}
          >
            {syncing ? 'Syncing...' : 'Sync from System'}
          </button>
        </div>
      </div>

      {playbook && (
        <div className="playbook-meta">
          <span className="meta-badge"><strong>Version:</strong> {playbook.version}</span>
          <span className="meta-badge"><strong>Status:</strong> {playbook.status}</span>
          <span className="meta-badge"><strong>Hash:</strong> {playbook.contentHash?.substring(0, 12) || 'local'}</span>
          {playbook.lastSyncedAt && (
            <span className="meta-badge">
              <strong>Last Synced:</strong> {new Date(playbook.lastSyncedAt).toLocaleString()}
            </span>
          )}
        </div>
      )}

      <div className="playbook-tabs">
        <button
          className={`playbook-tab ${activeTab === 'content' ? 'active' : ''}`}
          onClick={() => { setActiveTab('content'); clearSearch(); }}
        >
          Playbook Content
        </button>
        <button
          className={`playbook-tab ${activeTab === 'versions' ? 'active' : ''}`}
          onClick={() => setActiveTab('versions')}
        >
          Version History
        </button>
        <button
          className={`playbook-tab ${activeTab === 'audit' ? 'active' : ''}`}
          onClick={() => setActiveTab('audit')}
        >
          Audit Log
        </button>
      </div>

      {error && <div className="playbook-error">{error}</div>}

      {loading && <div className="playbook-loading">Loading playbook...</div>}

      {!loading && isSearching && searchResults.length > 0 && (
        <div className="playbook-search-results">
          <h3>Search Results ({searchResults.length})</h3>
          <button onClick={clearSearch} style={{ marginBottom: 12, cursor: 'pointer', background: 'none', border: '1px solid #d1d5db', padding: '4px 12px', borderRadius: 4 }}>
            Clear Search
          </button>
          {searchResults.map((r, i) => (
            <div key={i} className="search-result-item" onClick={clearSearch}>
              <div className="search-result-title">{r.title}</div>
              <div className="search-result-snippet">{r.snippet}</div>
              <div className="search-result-meta">v{r.version} | {r.category}</div>
            </div>
          ))}
        </div>
      )}

      {!loading && isSearching && searchResults.length === 0 && searchQuery && (
        <div className="playbook-search-results">
          <p>No results found for &quot;{searchQuery}&quot;</p>
          <button onClick={clearSearch} style={{ cursor: 'pointer', background: 'none', border: '1px solid #d1d5db', padding: '4px 12px', borderRadius: 4 }}>
            Clear Search
          </button>
        </div>
      )}

      {!loading && activeTab === 'content' && playbook && !isSearching && (
        <div className="playbook-content">
          <div className="playbook-toc">
            <h4>Table of Contents</h4>
            <ul className="playbook-toc-list">
              {SECTIONS.map(s => (
                <li key={s.id}><a href={`#${s.id}`}>{s.label}</a></li>
              ))}
            </ul>
          </div>
          <div
            className="playbook-markdown"
            dangerouslySetInnerHTML={{ __html: renderMarkdown(playbook.content) }}
          />
        </div>
      )}

      {!loading && activeTab === 'versions' && (
        <div className="playbook-version-panel">
          <h3>Version History</h3>
          {versions.length === 0 ? (
            <p>No version history available. Trigger a sync to initialize.</p>
          ) : (
            <ul className="version-list">
              {versions.map((v, i) => (
                <li key={v.version} className="version-item">
                  <span className={`version-badge ${i === 0 ? 'current' : ''}`}>
                    v{v.version}
                  </span>
                  <span className="version-reason">{v.changeReason || 'No description'}</span>
                  <span className="version-hash">{v.contentHash?.substring(0, 12)}</span>
                  <span className="version-date">{new Date(v.updatedAt).toLocaleDateString()}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {!loading && activeTab === 'audit' && (
        <div className="playbook-audit-panel">
          <h3>Audit Log</h3>
          {auditLog.length === 0 ? (
            <p>No audit entries yet. Access and sync events will appear here.</p>
          ) : (
            <ul className="audit-list">
              {auditLog.map(a => (
                <li key={a.auditId} className="audit-item">
                  <span className={`audit-action ${a.action}`}>{a.action}</span>
                  <span className="audit-actor">{a.actorId}</span>
                  <span>v{a.version}</span>
                  <span className="audit-time">{new Date(a.timestamp).toLocaleString()}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};

export default PlaybookViewer;
