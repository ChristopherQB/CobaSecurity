'use client';

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { dataApi } from '@/lib/api';

type LocalUser = { uid: string; email?: string | null; photoURL?: string | null };
type LocalSession = {
  user: LocalUser | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const Context = createContext<LocalSession | null>(null);

export function LocalSessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<LocalUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void dataApi<LocalUser>('me')
      .then(profile => { if (active) setUser(profile); })
      .catch(() => { if (active) setUser(null); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function login(username: string, password: string) {
    await dataApi('local-session', { method: 'POST', body: JSON.stringify({ username, password }) });
    setUser(await dataApi<LocalUser>('me'));
  }

  async function logout() {
    await dataApi('local-session', { method: 'DELETE' });
    setUser(null);
  }

  return <Context.Provider value={{ user, loading, login, logout }}>{children}</Context.Provider>;
}

export function useLocalSession() {
  return useContext(Context);
}
