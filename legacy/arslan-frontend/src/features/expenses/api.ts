import { api } from "@/lib/api";

export interface Expense { id: number; category: string; amount: number; description: string | null; date: string; }
export interface ExpenseCreateRequest { category: string; amount: number; description?: string; date: string; }

export const expensesApi = {
  list: (dateFrom?: string, dateTo?: string) => api.get<Expense[]>("/expenses", { date_from: dateFrom, date_to: dateTo }),
  create: (data: ExpenseCreateRequest) => api.post<Expense>("/expenses", data),
  delete: (id: number) => api.delete(`/expenses/${id}`),
};
