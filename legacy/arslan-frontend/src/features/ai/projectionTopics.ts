import {
  TrendingUp, ShieldAlert, Wallet, Boxes, Tag, Rocket,
  CalendarRange, Truck, ShoppingBasket, type LucideIcon,
} from "lucide-react";

export interface ProjectionTopic {
  id: string;
  label: string;
  description: string;
  icon: LucideIcon;
}

/** 9 topics — the original 6 from the prototype plus 3 added after
 *  researching what Gemini's tool/structured-output capabilities make
 *  newly feasible for a retail app (seasonal forecasting, reorder
 *  optimization, basket analysis). */
export const projectionTopics: ProjectionTopic[] = [
  { id: "growth-opportunities", label: "Growth Opportunities", description: "Where can the business expand or capture more revenue?", icon: TrendingUp },
  { id: "risk-assessment", label: "Risk Assessment", description: "What threats or vulnerabilities need attention?", icon: ShieldAlert },
  { id: "cash-flow-health", label: "Cash Flow Health", description: "Is spending sustainable relative to revenue?", icon: Wallet },
  { id: "inventory-health", label: "Inventory Health", description: "Are stock levels and turnover efficient?", icon: Boxes },
  { id: "pricing-strategy", label: "Pricing Strategy", description: "Are current prices optimized against trends?", icon: Tag },
  { id: "expansion-readiness", label: "Expansion Readiness", description: "Is the business positioned to scale?", icon: Rocket },
  { id: "seasonal-demand-forecasting", label: "Seasonal Demand Forecasting", description: "Which products swing with the season, and when?", icon: CalendarRange },
  { id: "supplier-reorder-optimization", label: "Supplier & Reorder Optimization", description: "Are restock timing and quantities efficient?", icon: Truck },
  { id: "customer-basket-cross-sell", label: "Customer Basket & Cross-Sell", description: "What do customers buy together, and what's missed?", icon: ShoppingBasket },
];
