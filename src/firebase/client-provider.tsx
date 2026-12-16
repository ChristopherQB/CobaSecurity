'use client';

import { ReactNode } from 'react';
import { FirebaseProvider } from './provider';
import { LocalSessionProvider } from '@/components/auth/local-session';
import { LOCAL_AUTH } from '@/lib/auth-mode';

interface FirebaseClientProviderProps {
  children: ReactNode;
}

export function FirebaseClientProvider({ children }: FirebaseClientProviderProps) {
  if (LOCAL_AUTH) return <LocalSessionProvider>{children}</LocalSessionProvider>;
  return <FirebaseProvider>{children}</FirebaseProvider>;
}
