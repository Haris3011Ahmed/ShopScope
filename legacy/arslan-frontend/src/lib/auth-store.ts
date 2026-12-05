import { create } from "zustand";
import { persist } from "zustand/middleware";

export type Role = "owner" | "cashier" | "stock_keeper";

export interface AuthUser {
  id: number;
  username: string;
  full_name: string;
  role: Role;
}

interface AuthState {
  token: string | null;
  user: AuthUser | null;
  isAuthenticated: boolean;
  setSession: (token: string, user: AuthUser) => void;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      token: null,
      user: null,
      isAuthenticated: false,
      setSession: (token, user) => set({ token, user, isAuthenticated: true }),
      clearSession: () => set({ token: null, user: null, isAuthenticated: false }),
    }),
    { name: "shopscope2-auth" }
  )
);
