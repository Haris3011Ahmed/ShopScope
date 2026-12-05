import { api } from "@/lib/api";

export interface ReturnCreateRequest { sale_id: number; items: { product_id: number; quantity: number }[]; reason?: string; }
export interface ReturnResponse { id: number; sale_id: number; items: { product_id: number; quantity: number }[]; reason: string | null; created_at: string; }

export const returnsApi = {
  create: (data: ReturnCreateRequest) => api.post<ReturnResponse>("/returns", data),
};
