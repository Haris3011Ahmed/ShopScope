import { api } from "@/lib/api";
import type { Role } from "@/lib/auth-store";

export interface StaffUser { id: number; username: string; full_name: string; role: Role; is_active: boolean; }
export interface StaffCreateRequest { username: string; password: string; full_name: string; role: Role; }
export interface StaffUpdateRequest { full_name?: string; role?: Role; is_active?: boolean; }

export const usersApi = {
  list: () => api.get<StaffUser[]>("/users"),
  create: (data: StaffCreateRequest) => api.post<StaffUser>("/users", data),
  update: (id: number, data: StaffUpdateRequest) => api.patch<StaffUser>(`/users/${id}`, data),
};
