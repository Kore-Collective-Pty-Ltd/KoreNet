import { useState, type FormEvent } from "react";
import { api } from "./api";
import { errorMessage } from "./audit";
import { accessTokenFrom, setSession } from "./session";
import { signInWithMicrosoft } from "./auth";

export function SignIn({ onAuthenticated }: { onAuthenticated: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!username || !password) return;
    setBusy(true);
    setError(null);
    try {
      const token = accessTokenFrom(await api.login(username, password));
      if (!token) throw new Error("Sign-in response did not include an access token");
      setSession(token);
      setPassword("");
      onAuthenticated();
    } catch (reason) {
      setError(`Sign-in failed: ${errorMessage(reason)}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="app">
      <section className="panel">
        <h2>Inspector Gadget — sign in</h2>
        <form onSubmit={(e) => void submit(e)}>
          <label>
            Username
            <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" />
          </label>
          <label>
            Password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
          </label>
          <button className="btn" type="submit" disabled={busy || !username || !password}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
        <div className="m365-signin">
          <button
            className="btn btn-m365"
            type="button"
            disabled={busy}
            onClick={() => {
              setBusy(true);
              setError(null);
              signInWithMicrosoft().catch((reason) => {
                setError(`Microsoft sign-in failed: ${errorMessage(reason)}`);
                setBusy(false);
              });
            }}
          >
            Sign in with Microsoft 365
          </button>
        </div>
        {error && <p className="error-banner" role="alert">{error}</p>}
      </section>
    </div>
  );
}
