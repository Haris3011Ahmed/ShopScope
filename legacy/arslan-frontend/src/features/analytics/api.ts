import { useApiGet } from "@/lib/use-api";
import { inventoryApi } from "@/features/inventory/api";
import { expensesApi } from "@/features/expenses/api";
import { salesApi } from "@/features/sales/api";

export interface ChartPoint { label: string; value: number; }

export function useAnalyticsData() {
  const products = useApiGet(() => inventoryApi.listProducts(), []);
  const sales = useApiGet(() => salesApi.list(), []);
  const expenses = useApiGet(() => expensesApi.list(), []);
  const categories = useApiGet(() => inventoryApi.listCategories(), []);

  const loading = products.loading || sales.loading || expenses.loading || categories.loading;

  const revenue = sales.data?.reduce((s, r) => s + r.total_amount, 0) ?? 0;
  const costByProductId = new Map(products.data?.map((p) => [p.id, p.cost_price]) ?? []);
  const cogs =
    sales.data?.reduce(
      (sum, sale) => sum + sale.items.reduce((isum, item) => isum + (costByProductId.get(item.product_id) ?? 0) * item.quantity, 0),
      0
    ) ?? 0;
  const totalExpenses = expenses.data?.reduce((s, e) => s + e.amount, 0) ?? 0;
  const inventoryValue = products.data?.reduce((s, p) => s + p.sell_price * p.stock_quantity, 0) ?? 0;
  const grossProfit = revenue - cogs;
  const netProfit = grossProfit - totalExpenses;

  const categoryIdToName = new Map(categories.data?.map((c) => [c.id, c.name]) ?? []);
  const productIdToCategoryId = new Map(products.data?.map((p) => [p.id, p.category_id]) ?? []);
  const revenueByCategory = new Map<string, number>();
  sales.data?.forEach((sale) =>
    sale.items.forEach((item) => {
      const catId = productIdToCategoryId.get(item.product_id);
      const name = catId !== undefined ? categoryIdToName.get(catId) : undefined;
      if (!name) return;
      revenueByCategory.set(name, (revenueByCategory.get(name) ?? 0) + item.subtotal);
    })
  );
  const categoryData: ChartPoint[] = Array.from(revenueByCategory.entries()).map(([label, value]) => ({ label, value: Number(value.toFixed(2)) }));

  const revenueByDate = new Map<string, number>();
  sales.data?.forEach((sale) => {
    const day = sale.created_at.slice(0, 10);
    revenueByDate.set(day, (revenueByDate.get(day) ?? 0) + sale.total_amount);
  });
  const trendData: ChartPoint[] = Array.from(revenueByDate.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([label, value]) => ({ label, value: Number(value.toFixed(2)) }));

  const revenueByProduct = new Map<string, { category: string; revenue: number }>();
  sales.data?.forEach((sale) =>
    sale.items.forEach((item) => {
      const catId = productIdToCategoryId.get(item.product_id);
      const catName = catId !== undefined ? categoryIdToName.get(catId) ?? "—" : "—";
      const existing = revenueByProduct.get(item.product_name);
      revenueByProduct.set(item.product_name, { category: catName, revenue: (existing?.revenue ?? 0) + item.subtotal });
    })
  );
  const topProducts = Array.from(revenueByProduct.entries())
    .map(([name, v]) => ({ name, category: v.category, revenue: Number(v.revenue.toFixed(2)) }))
    .sort((a, b) => b.revenue - a.revenue)
    .slice(0, 5);

  return {
    loading, revenue, cogs, grossProfit, totalExpenses, netProfit, inventoryValue,
    categoryData, trendData, topProducts, lowStockCount: products.data?.filter((p) => p.stock_quantity <= p.min_threshold).length ?? 0,
    productCount: products.data?.length ?? 0,
  };
}
