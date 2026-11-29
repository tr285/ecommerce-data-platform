import {
  Activity,
  BarChart3,
  BookOpen,
  CreditCard,
  DollarSign,
  GitBranch,
  LayoutDashboard,
  Package,
  Settings,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  UserMinus,
  Users,
} from "lucide-react";

export const NAV_GROUPS = [
  {
    label: "OVERVIEW",
    items: [{ id: "overview", label: "Executive Overview", icon: LayoutDashboard }],
  },
  {
    label: "ANALYTICS",
    items: [
      { id: "revenue", label: "Revenue Analytics", icon: DollarSign },
      { id: "customers", label: "Customer Analytics", icon: Users },
      { id: "products", label: "Product Analytics", icon: Package },
      { id: "payments", label: "Payment Analytics", icon: CreditCard },
    ],
  },
  {
    label: "REAL-TIME",
    items: [{ id: "events", label: "Live Events", icon: Activity }],
  },
  {
    label: "AI / MACHINE LEARNING",
    items: [
      { id: "churn", label: "Churn Prediction", icon: UserMinus },
      { id: "fraud", label: "Fraud Detection", icon: ShieldAlert },
      { id: "recommend", label: "Recommendations", icon: Sparkles },
      { id: "forecast", label: "Sales Forecasting", icon: TrendingUp },
      { id: "mlops", label: "ML Monitoring", icon: BarChart3 },
    ],
  },
  {
    label: "DATA ENGINEERING",
    items: [{ id: "pipeline", label: "Data Pipeline", icon: GitBranch }],
  },
  {
    label: "SYSTEM",
    items: [
      { id: "settings", label: "Settings", icon: Settings },
      { id: "docs", label: "Documentation", icon: BookOpen },
    ],
  },
];

export const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);
