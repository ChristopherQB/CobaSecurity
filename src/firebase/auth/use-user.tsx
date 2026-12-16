'use client';

import { useState, useEffect } from 'react';
import { onAuthStateChanged, User } from 'firebase/auth';
import { useOptionalAuth } from '../provider';
import { useLocalSession } from '@/components/auth/local-session';
import { signOut } from 'firebase/auth';

export const useUser = () => {
  const auth = useOptionalAuth();
  const local = useLocalSession();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!auth) return;
    const unsubscribe = onAuthStateChanged(auth, (user) => {
      setUser(user);
      setLoading(false);
    });

    return () => unsubscribe();
  }, [auth]);

  const logout = async () => {
    if (local) await local.logout();
    else if (auth) await signOut(auth);
  };

  return { user: local ? local.user : user, loading: local ? local.loading : loading, logout };
};
