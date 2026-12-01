// Login page. Offers a normal username/password form plus one-click "demo accounts"
// (fetched from /api/meta/demo-accounts, dev only) so the Mode 1 demo is fast to show.
import { FormEvent, useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getDemoAccounts } from "../api/client";
import type { DemoAccount } from "../api/client";

export default function Login() {
  const { signIn } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demos, setDemos] = useState<DemoAccount[]>([]);

  useEffect(() => {
    getDemoAccounts().then(setDemos).catch(() => setDemos([]));
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(username, password);
    } catch {
      setError("Invalid username or password");
    } finally {
      setBusy(false);
    }
  }

  async function quickLogin(acc: DemoAccount) {
    setError(null);
    setBusy(true);
    try {
      await signIn(acc.username, acc.password);
    } catch {
      setError("Quick login failed");
    } finally {
      setBusy(false);
    }
  }

  // Group demo accounts by domain for a tidy layout.
  const byDomain: Record<string, DemoAccount[]> = {};
  for (const d of demos) (byDomain[d.domain] ??= []).push(d);

  return (
    <div className="login-wrap">
      <div className="login-card">
        <h1>Privacy Enhancement Platform</h1>
        <p className="subtle">Sign in to continue</p>

        <form onSubmit={submit}>
          <label>Username or email</label>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
          <label>Password</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          {error && <div className="error">{error}</div>}
          <button type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>

        {demos.length > 0 && (
          <div className="demo-section">
            <p className="subtle">Or jump in as a demo role:</p>
            {Object.entries(byDomain).map(([domain, accounts]) => (
              <div key={domain} className="demo-group">
                <div className="demo-domain">{domain}</div>
                <div className="demo-buttons">
                  {accounts.map((a) => (
                    <button key={a.username} className="demo-btn" onClick={() => quickLogin(a)} disabled={busy}>
                      {a.role}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
