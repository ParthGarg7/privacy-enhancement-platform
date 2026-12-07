// Final onboarding step: authenticate into the chosen institution.
//
// Layout (white theme): quick demo access on TOP (one click signs in instantly, no password),
// then a divider, then manual entry BELOW — either the login form or, where self-signup is
// allowed, the create-account form. "Forgot password?" shows an honest contact-admin note
// (this demo has no self-service reset).
import { FormEvent, useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getDemoAccounts, getInstitutionRoles, extractErrorMessage } from "../api/client";
import type { DemoAccount, Institution } from "../api/client";

type Tab = "login" | "signup";

const MODE_SUBTITLE: Record<string, string> = {
  hospital: "Mode 1 · Internal Privacy Protection",
  university: "Mode 2 · Privacy-Preserving Sharing",
  banking: "Mode 3 · Privacy-Preserving AI / Analytics",
};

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
  const [showForgot, setShowForgot] = useState(false);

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

  // University (Mode 2) uses a single provisioned role, so self-signup is not offered there.
  const allowSignup = institution.domain_type !== "university";

  useEffect(() => {
    getDemoAccounts()
      .then((all) => setDemos(all.filter((a) => a.organization === institution.name)))
      .catch(() => setDemos([]));
    getInstitutionRoles(institution.id).then(setRoles).catch(() => setRoles([]));
  }, [institution]);

  function switchTab(next: Tab) {
    setTab(next);
    setError(null);
    setShowForgot(false);
  }

  async function doLogin(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(username, password);
    } catch (err) {
      setError(extractErrorMessage(err, "Invalid username or password"));
    } finally {
      setBusy(false);
    }
  }

  // Demo access: fill the login form with the seeded credentials. The user then presses
  // "Sign in" to enter — we deliberately do NOT auto-submit.
  function fillDemo(acc: DemoAccount) {
    setTab("login");
    setError(null);
    setShowForgot(false);
    setUsername(acc.username);
    setPassword(acc.password);
  }

  // All five fields are required — this gates the submit button (belt) and each input also
  // carries `required` so the browser blocks submission and points at the empty one (suspenders).
  const signupReady =
    suName.trim().length > 0 &&
    suUser.trim().length > 0 &&
    suPass.length > 0 &&
    suRole.length > 0 &&
    suKey.trim().length > 0;

  async function doSignup(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!signupReady) {
      setError("Please fill in every field before creating an account.");
      return;
    }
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
      setError(extractErrorMessage(err, "Could not create account"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-card auth-card">
        <button className="back-link" onClick={onBack}>&larr; Change institution</button>
        <h1>{institution.name}</h1>
        <p className="subtle">{MODE_SUBTITLE[institution.domain_type] ?? "Sign in to continue"}</p>

        {/* --- Quick demo access on top --- */}
        {demos.length > 0 && (
          <div className="demo-access">
            <div className="demo-access-head">Demo access</div>
            <p className="subtle small">Pick a role to fill the login form below, then press Sign in.</p>
            <div className="demo-access-grid">
              {demos.map((a) => (
                <button
                  key={a.username}
                  className="demo-access-card"
                  onClick={() => fillDemo(a)}
                  disabled={busy}
                >
                  <span className="demo-access-role">{a.role}</span>
                  <span className="demo-access-go">Fill form &rarr;</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* --- Divider --- */}
        <div className="auth-divider">
          <span>{tab === "signup" ? "or create a new account" : "or sign in with your credentials"}</span>
        </div>

        {/* --- Manual entry: login or signup --- */}
        {tab === "login" && (
          <form onSubmit={doLogin} className="auth-form">
            <label>Username or email</label>
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
            />
            <label>Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
            />
            {error && <div className="error">{error}</div>}
            <button className="primary-btn" type="submit" disabled={busy}>
              {busy ? "Signing in…" : "Sign in"}
            </button>
            <div className="auth-links">
              {allowSignup && (
                <button type="button" className="text-link" onClick={() => switchTab("signup")}>
                  No account? Create one
                </button>
              )}
              <button type="button" className="text-link" onClick={() => setShowForgot((s) => !s)}>
                Forgot password?
              </button>
            </div>
            {showForgot && (
              <div className="info-note">
                Password resets aren&rsquo;t self-service in this demo. Contact your institution&rsquo;s
                administrator to reset your password.
              </div>
            )}
          </form>
        )}

        {allowSignup && tab === "signup" && (
          <form onSubmit={doSignup} className="auth-form">
            <label>Full name</label>
            <input value={suName} onChange={(e) => setSuName(e.target.value)} required />
            <label>Username</label>
            <input value={suUser} onChange={(e) => setSuUser(e.target.value)} autoComplete="username" required />
            <label>Password</label>
            <input
              type="password"
              value={suPass}
              onChange={(e) => setSuPass(e.target.value)}
              autoComplete="new-password"
              required
            />
            <label>Role</label>
            <select value={suRole} onChange={(e) => setSuRole(e.target.value)} required>
              <option value="">— Select a role —</option>
              {roles.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            <label>Institution key</label>
            <input
              value={suKey}
              onChange={(e) => setSuKey(e.target.value)}
              placeholder="Provided by your institution"
              required
            />
            {institution.registration_key && (
              <p className="subtle small">
                Demo key for {institution.name}: <code>{institution.registration_key}</code>
              </p>
            )}
            {error && <div className="error">{error}</div>}
            <button className="primary-btn" type="submit" disabled={busy || !signupReady}>
              {busy ? "Creating…" : "Create account"}
            </button>
            <div className="auth-links">
              <button type="button" className="text-link" onClick={() => switchTab("login")}>
                Have an account? Log in
              </button>
            </div>
            <p className="subtle small">
              Admin accounts cannot be created here — they are provisioned by the institution.
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
