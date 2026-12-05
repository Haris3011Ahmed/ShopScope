import { Inbox } from "lucide-react";
import { ReactNode } from "react";

export function EmptyState({ title, desc, icon }: { title: string; desc?: string; icon?: ReactNode }) {
  return (
    <div className="empty-state">
      <div className="icon">{icon ?? <Inbox size={26} />}</div>
      <div className="title">{title}</div>
      {desc && <div className="desc">{desc}</div>}
    </div>
  );
}
