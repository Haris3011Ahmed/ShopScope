import { api } from "@/lib/api";
import type { ProductFull } from "@/features/inventory/api";

export interface Purchase { id: number; product_id: number; quantity: number; unit_cost: number; supplier: string | null; note: string | null; created_at: string; }
export interface PurchaseCreateRequest { product_id: number; quantity: number; unit_cost: number; supplier?: string; note?: string; }
export interface PurchaseResponse { purchase: Purchase; product: ProductFull; }

export const purchasesApi = {
  history: (productId?: number) => api.get<Purchase[]>("/purchases", { product_id: productId }),
  create: (data: PurchaseCreateRequest) => api.post<PurchaseResponse>("/purchases", data),
};
