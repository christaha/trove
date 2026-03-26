import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { apiFetch, apiFormPost } from "../api/client";

interface User {
  id: string;
  email: string;
  is_active: boolean;
  is_verified: boolean;
}

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  register: (email: string, password: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(
    () => localStorage.getItem("trove_token"),
  );
  const [isLoading, setIsLoading] = useState(true);

  // Load user from token on mount
  useEffect(() => {
    if (!token) {
      setIsLoading(false);
      return;
    }

    apiFetch<User>("/users/me")
      .then(setUser)
      .catch(() => {
        localStorage.removeItem("trove_token");
        setToken(null);
      })
      .finally(() => setIsLoading(false));
  }, [token]);

  const login = useCallback(async (email: string, password: string) => {
    const data = await apiFormPost<{ access_token: string }>(
      "/auth/jwt/login",
      { username: email, password },
    );
    localStorage.setItem("trove_token", data.access_token);
    setToken(data.access_token);

    const me = await apiFetch<User>("/users/me");
    setUser(me);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("trove_token");
    setToken(null);
    setUser(null);
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    await apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  }, []);

  return (
    <AuthContext.Provider value={{ user, token, isLoading, login, logout, register }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
