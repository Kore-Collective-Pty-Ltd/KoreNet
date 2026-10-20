import React, { useState, useEffect, useCallback } from 'react';
import { RefreshCw, Wand2, GitCompare, AlertTriangle } from 'lucide-react';
import { onboardingClient, DiscoveryQuestion } from '../services/onboardingClient';
import { ErrorBoundary } from './ErrorBoundary';

interface OnboardingDiscoveryWizardProps {
  user: { username: string; role: string; koreId?: string };
  token?: string | null;
}

/**
 * Discovery wizard surface — drives the module's /api/discovery endpoints:
 * fetch the question set, collect answers, accept → recommended template,
 * or compare candidate templates side-by-side. Fail-closed: unreachable
 * module renders an explicit error, never mock questions.
 */
export const OnboardingDiscoveryWizard: React.FC<OnboardingDiscoveryWizardProps> = ({ user }) => {
  const [questions, setQuestions] = useState<DiscoveryQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<unknown>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const loadQuestions = useCallback(async () => {
    setLoading(true);
    setError(null);
    onboardingClient.setActor(user.username);
    try {
      const q = await onboardingClient.questions();
      setQuestions(Array.isArray(q) ? q as DiscoveryQuestion[] : []);
    } catch (err) {
      setError(`discovery service unreachable: ${(err as Error).message}`);
    } finally {
      setLoading(false);
    }
  }, [user.username]);

  useEffect(() => { loadQuestions(); }, [loadQuestions]);

  const submit = async (mode: 'accept' | 'customise') => {
    setLoading(true);
    setError(null);
    try {
      const fn = mode === 'accept' ? onboardingClient.accept : onboardingClient.customise;
      setResult(await fn.call(onboardingClient, answers));
    } catch (err) {
      setError(`${mode} failed: ${(err as Error).message}`);
    } finally {
      setLoading(false);
    }
  };

  const missingRequired = questions.filter(q => q.required && !answers[q.key]).map(q => q.key);

  return (
    <ErrorBoundary>
      <div className="onboarding-discovery-wizard" style={{ padding: '1.5rem', maxWidth: 760 }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.25rem' }}>
          <Wand2 size={22} />
          <h1 style={{ margin: 0, fontSize: '1.25rem' }}>Onboarding Discovery Wizard</h1>
          <button onClick={loadQuestions} disabled={loading} style={{ marginLeft: 'auto' }}>
            <RefreshCw size={14} /> Reload
          </button>
        </header>

        {error && (
          <div role="alert" style={{ padding: '1rem', border: '1px solid #c33', borderRadius: 8, marginBottom: '1rem' }}>
            <AlertTriangle size={16} /> {error}
          </div>
        )}

        {questions.length > 0 && (
          <form onSubmit={e => { e.preventDefault(); submit('accept'); }}
                style={{ display: 'grid', gap: '0.9rem', marginBottom: '1.25rem' }}>
            {questions.map(q => (
              <label key={q.key} style={{ display: 'grid', gap: 4 }}>
                <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>
                  {q.label}{q.required ? ' *' : ''}
                </span>
                {q.options && q.options.length > 0 ? (
                  <select value={answers[q.key] ?? ''}
                          onChange={e => setAnswers(a => ({ ...a, [q.key]: e.target.value }))}>
                    <option value="">— choose —</option>
                    {q.options.map(o => <option key={o} value={o}>{o}</option>)}
                  </select>
                ) : (
                  <input value={answers[q.key] ?? ''}
                         onChange={e => setAnswers(a => ({ ...a, [q.key]: e.target.value }))} />
                )}
              </label>
            ))}

            <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.5rem' }}>
              <button type="submit" disabled={loading || missingRequired.length > 0}>
                <Wand2 size={14} /> Accept recommendation
              </button>
              <button type="button" disabled={loading}
                      onClick={() => submit('customise')}>
                <GitCompare size={14} /> Customise
              </button>
            </div>
            {missingRequired.length > 0 && (
              <span style={{ fontSize: '0.75rem', opacity: 0.7 }}>
                Required: {missingRequired.join(', ')}
              </span>
            )}
          </form>
        )}

        {result != null && (
          <section>
            <h2 style={{ fontSize: '1rem' }}>Recommendation</h2>
            <pre style={{ fontSize: '0.75rem', maxHeight: 320, overflow: 'auto',
                          padding: '0.75rem', border: '1px solid #4443', borderRadius: 8 }}>
              {JSON.stringify(result, null, 2)}
            </pre>
          </section>
        )}
      </div>
    </ErrorBoundary>
  );
};

export default OnboardingDiscoveryWizard;
