import { api } from "@/lib/api";

export interface PreviewProduct {
  name: string;
  category: string;
  cost_price: number;
  sell_price: number;
  stock_quantity: number;
  min_threshold: number;
  is_active: boolean;
}

export interface ImportPreviewResponse {
  filename: string;
  categories: string[];
  products: PreviewProduct[];
}

export interface ImportApplyResponse {
  categories_imported: number;
  products_imported: number;
  categories: string[];
}

function toFormData(file: File): FormData {
  const form = new FormData();
  form.append("file", file);
  return form;
}

export const importerApi = {
  preview: (file: File) => api.post<ImportPreviewResponse>("/import/preview", toFormData(file), true),
  apply: (file: File) => api.post<ImportApplyResponse>("/import/database", toFormData(file), true),
};
