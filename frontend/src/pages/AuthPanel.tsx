// Step 3 of onboarding: log in or sign up, scoped to the chosen institution.
// - Login: username + password (plus one-click demo roles for this institution).
// - Sign up: full name, username, password, role (admin excluded), and the institution key.
import { FormEvent, useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getDemoAccounts, getInstitutionRoles } from "../api/client";
import type { DemoAccount, Institution } from "../api/client";

type Tab = "login" | "signup";

function errorMessage(e: unknown, fallback: string): string {
  return (
    (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? fallback
  );
}

export default function AuthPanel({
  institution,
  onBack,
}: {
  institution: Institution;
  onBack: () => void;
}) {
  const { signIn, signUp } = useAuth();
  const [tab, setTab] = useState<Tab>("login");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Login fields
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [demos, setDemos] = useState<DemoAccount[]>([]);

  // Signup fields
  const [suName, setSuName] = useState("");
  const [suUser, setSuUser] = useState("");
  const [suPass, setSuPass] = useState("");
  const [suRole, setSuRole] = useState("");
  const [suKey, setSuKey] = useState("");
  const [roles, setRoles] = useState<string[]>([]);

  // Mode 2 (university) uses a single provisioned role, so self-signup is not offered there.
  const allowSignup = institution.domain_type !== "university";

  useEffect(() => {
    getDemoAccounts()
      .then((all) => setDemos(all.filter((a) => a.organization === institution.name)))
      .catch(() => setDemos([]));
    getInstitutionRoles(institution.id).then(setRoles).catch(() => setRoles([]));
  }, [institution]);

  async function doLogin(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(username, password);
    } catch (err) {
      setError(errorMessage(err, "Invalid username or password"));
    } finally {
      setBusy(false);
    }
  }

  async function quick(acc: DemoAccount) {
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

  async function doSignup(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signUp({
        org_id: institution.id,
        username: suUser,
        password: suPass,
        full_name: suName,
        role_name: suRole,
        registration_key: suKey,
      });
    } catch (err) {
      setError(errorMessage(err, "Could not create account"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-card">
        <button className="back-link" onClick={onBack}>&larr; Change institution</button>
        <h1>{institution.name}</h1>

        {allowSignup && (
          <div className="tabs">
            <button className={tab === "login" ? "tab active" : "tab"} onClick={() => setTab("login")}>
              Log in
            </button>
            <button className={tab === "signup" ? "tab active" : "tab"} onClick={() => setTab("signup")}>
              Sign up
            </button>
          </div>
        )}

        {tab === "login" && (
          <>
            <form onSubmit={doLogin}>
              <label>Username</label>
              <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
              <label>Password</label>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
              {error && <div className="error">{error}</div>}
              <button className="primary-btn" type="submit" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </button>
            </form>

            {demos.length > 0 && (
              <div className="demo-section">
                <p className="subtle">Demo roles for this institution:</p>
                <div className="demo-buttons">
                  {demos.map((a) => (
                    <button key={a.username} className="demo-btn" onClick={() => quick(a)} disabled={busy}>
                      {a.role}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </>
        )}

        {allowSignup && tab === "signup" && (
          <form onSubmit={doSignup}>
            <label>Full name</label>
            <input value={suName} onChange={(e) => setSuName(e.target.value)} />
            <label>Username</label>
            <input value={suUser} onChange={(e) => setSuUser(e.target.value)} />
            <label>Password</label>
            <input type="password" value={suPass} onChange={(e) => setSuPass(e.target.value)} />
            <label>Role</label>
            <select value={suRole} onChange={(e) => setSuRole(e.target.value)}>
              <option value="">— Select a role —</option>
              {roles.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            <label>Institution key</label>
            <input
              value={suKey}
              onChange={(e) => setSuKey(e.target.value)}
              placeholder="Provided by your institution"
            />
            {error && <div className="error">{error}</div>}
            <button className="primary-btn" type="submit" disabled={busy || !suRole}>
              {busy ? "Creating…" : "Create account"}
            </button>
            <p className="subtle small">
              Admin accounts cannot be created here — they are provisioned by the institution.
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
