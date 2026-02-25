import { createContext, useContext, useState } from 'react';
import type { ReactNode } from 'react';
import type { UserSession } from '../lib/api';
import { raspberryPiAPI } from '../lib/api';

interface UserContextType {
  session: UserSession | null;
  selectUser: (userId: number) => Promise<void>;
  logout: () => Promise<void>;
  isLoading: boolean;
}

const UserContext = createContext<UserContextType | undefined>(undefined);

export function UserProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<UserSession | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const selectUser = async (userId: number) => {
    setIsLoading(true);
    try {
      const newSession = await raspberryPiAPI.selectUser(userId);
      setSession(newSession);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    if (!session) return;
    
    setIsLoading(true);
    try {
      await raspberryPiAPI.logout(session.session_id);
      setSession(null);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <UserContext.Provider value={{ session, selectUser, logout, isLoading }}>
      {children}
    </UserContext.Provider>
  );
}

export function useUser() {
  const context = useContext(UserContext);
  if (context === undefined) {
    throw new Error('useUser must be used within a UserProvider');
  }
  return context;
}
