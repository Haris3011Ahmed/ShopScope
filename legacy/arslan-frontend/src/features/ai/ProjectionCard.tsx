import { useRef } from "react";
import { categoryColors } from "@/lib/category-color";
import { ThinkingLoader } from "@/components/ui/ThinkingLoader";
import type { ProjectionTopic } from "./projectionTopics";

interface ProjectionCardProps {
  topic: ProjectionTopic;
  index: number;
  loading: boolean;
  generated: boolean;
  onOpen: () => void;
}

export function ProjectionCard({ topic, index, loading, generated, onOpen }: ProjectionCardProps) {
  const ref = useRef<HTMLButtonElement>(null);
  const [a, b] = categoryColors(topic.id);
  const Icon = topic.icon;

  function handleMouseMove(e: React.MouseEvent<HTMLButtonElement>) {
    const el = ref.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    el.style.transform = `perspective(700px) rotateX(${y * -6}deg) rotateY(${x * 6}deg) translateY(-3px)`;
  }
  function handleMouseLeave() {
    if (ref.current) ref.current.style.transform = "perspective(700px) rotateX(0) rotateY(0) translateY(0)";
  }

  return (
    <button
      ref={ref}
      className={`projection-card ${generated ? "generated" : ""}`}
      style={{ animationDelay: `${index * 0.05}s`, ["--pc-a" as any]: a, ["--pc-b" as any]: b }}
      onClick={onOpen}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      <div className="projection-card-icon"><Icon size={20} /></div>
      <div className="projection-card-text">
        <div className="projection-card-label">{topic.label}</div>
        <div className="projection-card-desc">{topic.description}</div>
      </div>
      <div className="projection-card-footer">
        {loading ? <ThinkingLoader label="Generating" /> : (
          <span className="projection-card-cta">{generated ? "View insight →" : "Generate insight →"}</span>
        )}
      </div>
    </button>
  );
}
