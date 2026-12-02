// Auth context: holds the current user and exposes login/logout.
// On mount, if a token exists, it tries to load the user (/auth/me); a 401 clears it.
import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import * as apiClient from "../api/client";
import type { User } from "../api/client";

interface SignUpPayload {
  org_id: string;
  username: string;
  password: string;
  full_name: string;
  role_name: string;
  registration_key: string;
}

interface AuthState {
  user: User | null;
  loading: boolean;
  signIn: (usernameOrEmail: string, password: string) => Promise<void>;
  signUp: (payload: SignUpPayload) => Promise<void>;
  signOut: () => void;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Try to restore the session from a stored token on first load.
  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      setLoading(false);
      return;
    }
    apiClient
      .getMe()
      .then(setUser)
      .catch(() => {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
      })
      .finally(() => setLoading(false));
  }, []);

  async function signIn(usernameOrEmail: string, password: string) {
    await apiClient.login(usernameOrEmail, password);
    setUser(await apiClient.getMe());
  }

  async function signUp(payload: SignUpPayload) {
    await apiClient.signup(payload);
    setUser(await apiClient.getMe());
  }

  function signOut() {
    apiClient.logout();
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, signIn, signUp, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

// Convenience hook.
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
