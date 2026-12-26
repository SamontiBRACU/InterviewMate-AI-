import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { clearSession, login, refreshSession, request, type Me } from "./api";

type Auth = {
  user: Me | null;
  loading: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  forget: () => void;
  setUser: (user: Me) => void;
};

const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    refreshSession()
      .then(async (ok) => ok && setUser(await request<Me>("/me")))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  function forget() {
    clearSession();
    setUser(null);
  }

  async function signIn(email: string, password: string) {
    await login(email, password);
    setUser(await request<Me>("/me"));
  }

  async function signOut() {
    await request("/auth/logout", "POST");
    forget();
  }

  return <Context.Provider value={{ user, loading, signIn, signOut, forget, setUser }}>{children}</Context.Provider>;
}

export function useAuth(): Auth {
  const auth = useContext(Context);
  if (!auth) throw new Error("AuthProvider is missing");
  return auth;
}
