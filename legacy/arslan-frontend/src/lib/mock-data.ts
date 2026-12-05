import { ApiError } from "./errors";

function sleep(ms: number) {
  return new Promise((r) => setTimeout(r, ms));
}

function fail(status: number, detail: string): never {
  throw new ApiError(status, { detail });
}

function getPersistedUser() {
  try {
    const raw = localStorage.getItem("shopscope2-auth");
    if (!raw) return null;
    return JSON.parse(raw)?.state?.user ?? null;
  } catch {
    return null;
  }
}

const categories = [
  { id: 1, name: "Groceries" },
  { id: 2, name: "Cosmetics" },
  { id: 3, name: "Stationery" },
];

let products: {
  id: number;
  name: string;
  category_id: number;
  image_path: string | null;
  cost_price: number;
  sell_price: number;
  stock_quantity: number;
  min_threshold: number;
  is_active: boolean;
}[] = [
  { id: 1, name: "Nescafe Coffee 200g", category_id: 1, image_path: null, cost_price: 420, sell_price: 560, stock_quantity: 34, min_threshold: 10, is_active: true },
  { id: 2, name: "Basmati Rice 5kg", category_id: 1, image_path: null, cost_price: 1100, sell_price: 1350, stock_quantity: 18, min_threshold: 5, is_active: true },
  { id: 3, name: "Dior J'adore 50ml", category_id: 2, image_path: null, cost_price: 8200, sell_price: 10500, stock_quantity: 3, min_threshold: 5, is_active: true },
  { id: 4, name: "Gucci Bloom Eau de Parfum", category_id: 2, image_path: null, cost_price: 9000, sell_price: 11800, stock_quantity: 12, min_threshold: 4, is_active: true },
  { id: 5, name: "A4 Notebook (200 pages)", category_id: 3, image_path: null, cost_price: 85, sell_price: 140, stock_quantity: 60, min_threshold: 15, is_active: true },
  { id: 6, name: "Gel Pen Pack (5pc)", category_id: 3, image_path: null, cost_price: 120, sell_price: 190, stock_quantity: 40, min_threshold: 10, is_active: true },
];

let staff = [
  { id: 1, username: "owner", full_name: "Yousuf Javed", role: "owner" as const, is_active: true },
  { id: 2, username: "cashier1", full_name: "Amina Cashier", role: "cashier" as const, is_active: true },
  { id: 3, username: "stock1", full_name: "Bilal Stock", role: "stock_keeper" as const, is_active: true },
];

let purchases = [
  { id: 1, product_id: 1, quantity: 20, unit_cost: 410, supplier: "City Distributors", note: null, created_at: "2026-11-10T09:00:00Z" },
  { id: 2, product_id: 2, quantity: 10, unit_cost: 1080, supplier: "Grain Traders Co", note: null, created_at: "2026-11-12T09:00:00Z" },
];

let sales: {
  id: number; cashier_name: string;
  items: { product_id: number; product_name: string; quantity: number; unit_price: number; subtotal: number }[];
  total_amount: number; payment_method: string; customer_name: string | null; created_at: string;
}[] = [
  {
    id: 1, cashier_name: "Amina Cashier",
    items: [
      { product_id: 1, product_name: "Nescafe Coffee 200g", quantity: 2, unit_price: 560, subtotal: 1120 },
      { product_id: 5, product_name: "A4 Notebook (200 pages)", quantity: 3, unit_price: 140, subtotal: 420 },
    ],
    total_amount: 1540, payment_method: "cash", customer_name: null, created_at: "2026-11-15T11:20:00Z",
  },
  {
    id: 2, cashier_name: "Amina Cashier",
    items: [{ product_id: 4, product_name: "Gucci Bloom Eau de Parfum", quantity: 1, unit_price: 11800, subtotal: 11800 }],
    total_amount: 11800, payment_method: "card", customer_name: "Hira Shah", created_at: "2026-11-18T14:05:00Z",
  },
  {
    id: 3, cashier_name: "Amina Cashier",
    items: [
      { product_id: 2, product_name: "Basmati Rice 5kg", quantity: 1, unit_price: 1350, subtotal: 1350 },
      { product_id: 6, product_name: "Gel Pen Pack (5pc)", quantity: 4, unit_price: 190, subtotal: 760 },
    ],
    total_amount: 2110, payment_method: "cash", customer_name: null, created_at: "2026-11-20T16:40:00Z",
  },
];

let expenses = [
  { id: 1, category: "Rent", amount: 45000, description: "November shop rent", date: "2026-11-01" },
  { id: 2, category: "Utilities", amount: 6200, description: "Electricity bill", date: "2026-11-05" },
];

let nextProductId = 7, nextPurchaseId = 3, nextSaleId = 4, nextExpenseId = 3, nextUserId = 4;

/** Current in-memory demo store state, sent only to the local AI service while mock mode is enabled. */
export function getMockAiContext() {
  return { categories, products, sales, expenses, purchases };
}

function buildMockInsight(topicId: string) {
  const library: Record<string, any> = {
    "growth-opportunities": {
      summary: "Cosmetics is driving disproportionate revenue relative to its catalog size, while Stationery lags despite consistent foot traffic — reallocating shelf space and marketing could compound existing momentum.",
      strengths: ["Cosmetics category converts at a notably higher average order value.", "Repeat customers show up most often in the fragrance subcategory."],
      weaknesses: ["Stationery's revenue share hasn't grown despite stable unit sales.", "No cross-category bundling currently captured in transaction data."],
      points_of_concern: ["Over-reliance on a small number of high-ticket fragrance SKUs for total revenue."],
      opportunities: ["Bundle a stationery item with every cosmetics purchase above a price threshold.", "Expand the fragrance subcategory with two to three adjacent SKUs."],
      actions: [
        { action: "Create a 'notebook + pen' bundle discount at checkout", rationale: "Stationery units move steadily but never anchor a larger basket.", confidence_score: 0.74, estimated_impact: "Medium impact" },
        { action: "Add 2 new fragrance SKUs in the next restock", rationale: "Fragrance already outperforms category average by a wide margin.", confidence_score: 0.81, estimated_impact: "High impact" },
      ],
    },
    "risk-assessment": {
      summary: "Three SKUs sit at or below their low-stock threshold while carrying above-average demand, creating real stockout exposure heading into the next restock cycle.",
      strengths: ["Most categories maintain healthy buffer stock relative to threshold."],
      weaknesses: ["Dior J'adore is critically low with continued demand.", "No automatic reorder trigger currently in place."],
      points_of_concern: ["A single-supplier dependency exists for the fragrance category."],
      opportunities: ["Set a reorder point slightly above the current min_threshold for fast movers."],
      actions: [
        { action: "Restock Dior J'adore within the next purchase cycle", rationale: "Current stock is below threshold with continued sell-through.", confidence_score: 0.88, estimated_impact: "High impact" },
      ],
    },
  };

  return (
    library[topicId] ?? {
      summary: `Early signals for "${topicId.replace(/-/g, " ")}" are inconclusive with the current volume of recorded data — generate more sales and purchase history for a sharper read.`,
      strengths: ["Baseline data is being tracked consistently across categories."],
      weaknesses: ["Sample size is still small for a confident trend read in this area."],
      points_of_concern: ["No immediate red flags identified from available data."],
      opportunities: ["Revisit this module after another week of recorded transactions."],
      actions: [
        { action: "Continue logging sales and purchases as usual", rationale: "More data directly improves the quality of this specific insight.", confidence_score: 0.6, estimated_impact: "Low impact" },
      ],
    }
  );
}

// ---------- Ask ShopScope: keyword-routed mock "tool calling" ----------

function realLowStock() {
  return products.filter((p) => p.stock_quantity <= p.min_threshold);
}
function realRevenueByCategory() {
  const byId = new Map(categories.map((c) => [c.id, c.name]));
  const totals = new Map<string, number>();
  sales.forEach((s) => s.items.forEach((item) => {
    const product = products.find((p) => p.id === item.product_id);
    const catName = product ? byId.get(product.category_id) ?? "—" : "—";
    totals.set(catName, (totals.get(catName) ?? 0) + item.subtotal);
  }));
  return Array.from(totals.entries()).sort((a, b) => b[1] - a[1]);
}
function realTopProducts(limit = 3) {
  const totals = new Map<string, number>();
  sales.forEach((s) => s.items.forEach((item) => {
    totals.set(item.product_name, (totals.get(item.product_name) ?? 0) + item.subtotal);
  }));
  return Array.from(totals.entries()).sort((a, b) => b[1] - a[1]).slice(0, limit);
}
function realExpenseTotal() {
  return expenses.reduce((s, e) => s + e.amount, 0);
}
function realInventoryValue() {
  return products.reduce((s, p) => s + p.sell_price * p.stock_quantity, 0);
}

function buildChatResponse(message: string): { reply: string; tool_calls: { name: string; label: string; resultSummary: string }[] } {
  const msg = message.toLowerCase();
  const toolCalls: { name: string; label: string; resultSummary: string }[] = [];

  const mentionsStock = /low stock|running low|restock|out of stock/.test(msg);
  const mentionsRevenueCat = /revenue by category|category.*revenue|which category/.test(msg);
  const mentionsTopProducts = /top product|best sell|losing demand|declining|underperform/.test(msg);
  const mentionsExpense = /expense|spend|spent|cost.*month/.test(msg);
  const mentionsInventoryValue = /inventory value|worth|total stock value/.test(msg);

  let reply = "";

  if (mentionsStock) {
    const low = realLowStock();
    toolCalls.push({ name: "get_low_stock_items", label: "Low stock items", resultSummary: `Found ${low.length} item(s) at or below threshold` });
    reply = low.length
      ? `You have ${low.length} product${low.length > 1 ? "s" : ""} running low: ${low.map((p) => `${p.name} (${p.stock_quantity} left)`).join(", ")}. I'd prioritize restocking whichever of these still has active demand first.`
      : "Nothing is currently below its low-stock threshold — inventory buffers look healthy right now.";
  } else if (mentionsRevenueCat) {
    const rev = realRevenueByCategory();
    toolCalls.push({ name: "get_revenue_by_category", label: "Revenue by category", resultSummary: `Aggregated ${rev.length} categories from sales history` });
    reply = rev.length
      ? `By revenue, your categories rank: ${rev.map(([name, val]) => `${name} (Rs ${val.toFixed(2)})`).join(", then ")}. ${rev[0][0]} is clearly your strongest category right now.`
      : "There isn't enough sales history yet to break revenue down by category.";
  } else if (mentionsTopProducts) {
    const top = realTopProducts(3);
    toolCalls.push({ name: "get_top_products", label: "Top products", resultSummary: `Ranked ${top.length} products by revenue` });
    reply = top.length
      ? `Your top performers by revenue are: ${top.map(([name, val]) => `${name} (Rs ${val.toFixed(2)})`).join(", ")}. Nothing in the current data stands out as actively declining yet — that reads clearer once you've logged a few more weeks of sales.`
      : "There's no sales history yet to rank products by.";
  } else if (mentionsExpense) {
    const total = realExpenseTotal();
    toolCalls.push({ name: "get_expense_summary", label: "Expense summary", resultSummary: `Summed ${expenses.length} logged expenses` });
    reply = `You've logged Rs ${total.toFixed(2)} in expenses so far, across ${expenses.length} entries — mostly ${expenses[0]?.category ?? "general costs"}. That's holding steady against your current revenue.`;
  } else if (mentionsInventoryValue) {
    const val = realInventoryValue();
    toolCalls.push({ name: "get_inventory_value", label: "Inventory value", resultSummary: "Computed sell-price × stock across active products" });
    reply = `Your current inventory is worth approximately Rs ${val.toFixed(2)} at sell price across all active products.`;
  } else {
    // two-tool example: a broader "how's the business doing" question
    const low = realLowStock();
    const rev = realRevenueByCategory();
    toolCalls.push({ name: "get_low_stock_items", label: "Low stock items", resultSummary: `Found ${low.length} item(s) at or below threshold` });
    toolCalls.push({ name: "get_revenue_by_category", label: "Revenue by category", resultSummary: `Aggregated ${rev.length} categories from sales history` });
    reply = `Overall things look steady — ${rev[0]?.[0] ?? "your top category"} is carrying most of your revenue, and ${low.length ? `${low.length} product${low.length > 1 ? "s" : ""} need restocking soon` : "stock levels are healthy across the board"}. Ask me something more specific — like pricing, a single product, or expenses — for a sharper answer.`;
  }

  return { reply, tool_calls: toolCalls };
}

export async function mockRequest<T>(
  path: string,
  opts: { method?: string; body?: any; params?: Record<string, any>; isForm?: boolean }
): Promise<T> {
  await sleep(220);
  const method = (opts.method ?? "GET").toLowerCase();
  const params = opts.params ?? {};
  const body = opts.isForm ? {} : opts.body ?? {};

  if (path === "/auth/login" && method === "post") {
    const username = (body.username ?? "owner").toLowerCase();
    const role = username.includes("cashier") ? "cashier" : username.includes("stock") ? "stock_keeper" : "owner";
    return { access_token: "mock-token", token_type: "bearer", user: { id: 1, username: body.username ?? "owner", full_name: body.username ?? "Preview User", role } } as T;
  }
  if (path === "/auth/me" && method === "get") {
    const user = getPersistedUser();
    if (!user) fail(401, "Not authenticated");
    return user as T;
  }

  if (path === "/categories" && method === "get") return categories as T;
  if (path === "/categories" && method === "post") {
    const cat = { id: categories.length + 1, name: body.name };
    categories.push(cat);
    return cat as T;
  }

  if (path === "/products/low-stock" && method === "get") {
    return products.filter((p) => p.stock_quantity <= p.min_threshold) as T;
  }
  if (path === "/products" && method === "get") {
    let result = products.filter((p) => p.is_active);
    if (params.category_id) result = result.filter((p) => p.category_id === Number(params.category_id));
    if (params.search) {
      const s = String(params.search).toLowerCase();
      result = result.filter((p) => p.name.toLowerCase().includes(s));
    }
    return result as T;
  }
  if (path === "/products" && method === "post") {
    const product = { id: nextProductId++, is_active: true, image_path: null, ...body };
    products.push(product);
    return product as T;
  }
  const productMatch = path.match(/^\/products\/(\d+)$/);
  if (productMatch) {
    const id = Number(productMatch[1]);
    if (method === "patch") {
      const { stock_quantity, ...editable } = body;
      products = products.map((p) => (p.id === id ? { ...p, ...editable } : p));
      return products.find((p) => p.id === id) as T;
    }
    if (method === "delete") {
      products = products.map((p) => (p.id === id ? { ...p, is_active: false } : p));
      return null as T;
    }
  }
  if (path.match(/^\/products\/\d+\/image$/) && method === "post") {
    const id = Number(path.split("/")[2]);
    products = products.map((p) => (p.id === id ? { ...p, image_path: "/mock/placeholder.png" } : p));
    return products.find((p) => p.id === id) as T;
  }

  if (path === "/users" && method === "get") return staff as T;
  if (path === "/users" && method === "post") {
    const user = { id: nextUserId++, username: body.username, full_name: body.full_name, role: body.role, is_active: true };
    staff.push(user);
    return user as T;
  }
  const userMatch = path.match(/^\/users\/(\d+)$/);
  if (userMatch && method === "patch") {
    const id = Number(userMatch[1]);
    staff = staff.map((u) => (u.id === id ? { ...u, ...body } : u));
    return staff.find((u) => u.id === id) as T;
  }

  if (path === "/purchases" && method === "get") {
    let result = purchases;
    if (params.product_id) result = result.filter((p) => p.product_id === Number(params.product_id));
    return result as T;
  }
  if (path === "/purchases" && method === "post") {
    const product = products.find((p) => p.id === body.product_id);
    if (!product) fail(400, "Product not found");
    const currentStock = product.stock_quantity;
    const currentCost = product.cost_price;
    const newCost = currentStock === 0 ? body.unit_cost : (currentStock * currentCost + body.quantity * body.unit_cost) / (currentStock + body.quantity);
    product.stock_quantity += body.quantity;
    product.cost_price = Number(newCost.toFixed(2));
    const purchase = { id: nextPurchaseId++, product_id: body.product_id, quantity: body.quantity, unit_cost: body.unit_cost, supplier: body.supplier ?? null, note: body.note ?? null, created_at: new Date().toISOString() };
    purchases.push(purchase);
    return { purchase, product } as T;
  }

  if (path === "/sales" && method === "get") return sales as T;
  if (path === "/sales" && method === "post") {
    const items: { product_id: number; quantity: number }[] = body.items ?? [];
    for (const item of items) {
      const product = products.find((p) => p.id === item.product_id);
      if (!product || product.stock_quantity < item.quantity) fail(400, `Not enough stock for ${product?.name ?? "item"}`);
    }
    const saleItems = items.map((item) => {
      const product = products.find((p) => p.id === item.product_id)!;
      product.stock_quantity -= item.quantity;
      return { product_id: product.id, product_name: product.name, quantity: item.quantity, unit_price: product.sell_price, subtotal: Number((product.sell_price * item.quantity).toFixed(2)) };
    });
    const sale = { id: nextSaleId++, cashier_name: getPersistedUser()?.full_name ?? "Preview Cashier", items: saleItems, total_amount: Number(saleItems.reduce((s, i) => s + i.subtotal, 0).toFixed(2)), payment_method: body.payment_method, customer_name: body.customer_name ?? null, created_at: new Date().toISOString() };
    sales.push(sale);
    return sale as T;
  }
  const saleMatch = path.match(/^\/sales\/(\d+)$/);
  if (saleMatch && method === "get") {
    const sale = sales.find((s) => s.id === Number(saleMatch[1]));
    if (!sale) fail(404, "Sale not found");
    return sale as T;
  }

  if (path === "/returns" && method === "post") {
    const sale = sales.find((s) => s.id === body.sale_id);
    if (!sale) fail(400, "Sale not found");
    for (const item of body.items) {
      const product = products.find((p) => p.id === item.product_id);
      if (product) product.stock_quantity += item.quantity;
    }
    return { id: Date.now(), sale_id: body.sale_id, items: body.items, reason: body.reason ?? null, created_at: new Date().toISOString() } as T;
  }

  if (path === "/expenses" && method === "get") {
    let result = expenses;
    if (params.date_from) result = result.filter((e) => e.date >= params.date_from);
    if (params.date_to) result = result.filter((e) => e.date <= params.date_to);
    return result as T;
  }
  if (path === "/expenses" && method === "post") {
    const expense = { id: nextExpenseId++, ...body };
    expenses.push(expense);
    return expense as T;
  }
  const expenseMatch = path.match(/^\/expenses\/(\d+)$/);
  if (expenseMatch && method === "delete") {
    const id = Number(expenseMatch[1]);
    expenses = expenses.filter((e) => e.id !== id);
    return null as T;
  }

  const projectionMatch = path.match(/^\/ai\/projections\/([a-z0-9-]+)$/);
  if (projectionMatch && method === "post") {
    await sleep(700);
    const topicId = projectionMatch[1];
    return { topic: topicId, ...buildMockInsight(topicId) } as T;
  }

  if (path === "/ai/chat" && method === "post") {
    await sleep(500);
    return buildChatResponse(body.message ?? "") as T;
  }

  fail(404, `Mock route not implemented: ${method.toUpperCase()} ${path}`);
}
