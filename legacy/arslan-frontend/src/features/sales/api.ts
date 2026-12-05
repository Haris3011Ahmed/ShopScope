import { api } from "@/lib/api";

export interface SaleReceiptItem {
  product_id: number; product_name: string; quantity: number; unit_price: number; subtotal: number;
}
export interface SaleReceipt {
  id: number; cashier_name: string; items: SaleReceiptItem[]; total_amount: number;
  payment_method: string; customer_name: string | null; created_at: string;
}
export interface SaleCreateRequest {
  items: { product_id: number; quantity: number }[]; payment_method: string; customer_name?: string;
}

export const salesApi = {
  list: (dateFrom?: string, dateTo?: string) => api.get<SaleReceipt[]>("/sales", { date_from: dateFrom, date_to: dateTo }),
  create: (data: SaleCreateRequest) => api.post<SaleReceipt>("/sales", data),
  get: (id: number) => api.get<SaleReceipt>(`/sales/${id}`),
};
