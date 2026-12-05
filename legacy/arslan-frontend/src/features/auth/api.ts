import { api } from "@/lib/api";
import { useApiMutation } from "@/lib/use-api";
import { useAuthStore, type AuthUser } from "@/lib/auth-store";

interface LoginResponse { access_token: string; token_type: string; user: AuthUser; }

export function useLogin() {
  const setSession = useAuthStore((s) => s.setSession);
  return useApiMutation(async (username: string, password: string) => {
    const res = await api.post<LoginResponse>("/auth/login", { username, password });
    setSession(res.access_token, res.user);
    return res;
  });
}
