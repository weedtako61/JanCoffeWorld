import { create } from 'zustand';

export interface AdminUser {
  id: number;
  email: string;
  name: string;
  role: 'admin' | 'manager' | string;
  must_change_password?: boolean;
}

interface AuthState {
  accessToken: string | null;
  user: AdminUser | null;
  setSession: (token: string, user: AdminUser) => void;
  setToken: (token: string | null) => void;
  clear: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  setSession: (accessToken, user) => set({ accessToken, user }),
  setToken: (accessToken) => set({ accessToken }),
  clear: () => set({ accessToken: null, user: null })
}));