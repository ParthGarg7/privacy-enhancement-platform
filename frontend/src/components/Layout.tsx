// Shared app shell: top bar with the mode name, the signed-in role/org, and sign-out.
import { ReactNode } from "react";
import { useAuth } from "../context/AuthContext";

export default function Layout({ modeLabel, children }: { modeLabel: string; children: ReactNode }) {
  const { user, signOut } = useAuth();
  return (
    <div className="app">
      <header className="topbar">
        <div>
          <strong>Privacy Enhancement Platform</strong>
          <span className="mode-tag">{modeLabel}</span>
        </div>
        <div className="topbar-right">
          {user?.organization && <span className="org-name">{user.organization}</span>}
          <span className="role-badge">{user?.roles.join(", ") || "no role"}</span>
          <button className="link-btn" onClick={signOut}>Sign out</button>
        </div>
      </header>
      {children}
    </div>
  );
}
