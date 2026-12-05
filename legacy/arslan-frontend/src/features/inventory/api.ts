import { api } from "@/lib/api";

export interface Category { id: number; name: string; }
export interface ProductFull {
  id: number; name: string; category_id: number; image_path: string | null;
  cost_price: number; sell_price: number; stock_quantity: number; min_threshold: number; is_active: boolean;
}
export interface ProductSaleView { id: number; name: string; sell_price: number; stock_quantity: number; image_path: string | null; }
export interface ProductCreateRequest {
  name: string; category_id: number; cost_price: number; sell_price: number; stock_quantity: number; min_threshold: number;
}
export interface ProductFilters { category_id?: number; search?: string; low_stock_only?: boolean; }

export const inventoryApi = {
  listCategories: () => api.get<Category[]>("/categories"),
  createCategory: (name: string) => api.post<Category>("/categories", { name }),
  listProducts: (filters: ProductFilters = {}) => api.get<ProductFull[]>("/products", filters),
  listPOSProducts: (search: string) => api.get<ProductSaleView[]>("/products", { search }),
  lowStock: () => api.get<ProductFull[]>("/products/low-stock"),
  createProduct: (data: ProductCreateRequest) => api.post<ProductFull>("/products", data),
  updateProduct: (id: number, data: Partial<ProductCreateRequest>) => api.patch<ProductFull>(`/products/${id}`, data),
  deleteProduct: (id: number) => api.delete(`/products/${id}`),
  uploadImage: (id: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api.post<ProductFull>(`/products/${id}/image`, form, true);
  },
};
