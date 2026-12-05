import { ReactNode } from "react";

interface PageHeaderProps {
  icon: ReactNode;
  eyebrow: string;
  title: string;
  subtitle?: string;
  action?: ReactNode;
  compact?: boolean;
}

/** Shared hero header used atop every page so scale/gradient drama is
 *  structural, not something each page has to remember to add. */
export function PageHeader({ icon, eyebrow, title, subtitle, action, compact }: PageHeaderProps) {
  return (
    <div className={`page-header-hero ${compact ? "compact" : ""}`}>
      <div className="page-header-icon">{icon}</div>
      <div className="page-header-text">
        <div className="hero-eyebrow"><span className="bar" />{eyebrow}</div>
        <h1 className={`page-header-title ${compact ? "compact" : ""}`}>{title}</h1>
        {subtitle && <p className="page-header-sub">{subtitle}</p>}
      </div>
      {action && <div className="page-header-action">{action}</div>}
    </div>
  );
}
