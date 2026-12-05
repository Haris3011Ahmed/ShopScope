import { useState } from "react";
import { Sparkles } from "lucide-react";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { useApiMutation } from "@/lib/use-api";
import { projectionTopics } from "./projectionTopics";
import { ProjectionCard } from "./ProjectionCard";
import { ProjectionDetailPanel } from "./ProjectionDetailPanel";
import { ProjectionsIllustration } from "./ProjectionsIllustration";
import { aiApi, type ProjectionInsight } from "./api";

export function ProjectionsPage() {
  const [insights, setInsights] = useState<Record<string, ProjectionInsight>>({});
  const [activeTopicId, setActiveTopicId] = useState<string | null>(null);
  const [loadingTopicId, setLoadingTopicId] = useState<string | null>(null);
  const [glowPos, setGlowPos] = useState({ x: -300, y: -300 });
  const generate = useApiMutation(aiApi.generateProjection);

  async function handleOpen(topicId: string) {
    setActiveTopicId(topicId);
    if (!insights[topicId]) await fetchInsight(topicId);
  }

  async function fetchInsight(topicId: string) {
    setLoadingTopicId(topicId);
    const res = await generate.mutate(topicId);
    if (res) setInsights((prev) => ({ ...prev, [topicId]: res }));
    setLoadingTopicId(null);
  }

  const activeTopic = projectionTopics.find((t) => t.id === activeTopicId);

  return (
    <div
      className="page-curtain-wrap"
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        setGlowPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
      }}
    >
      <PageCurtain />
      <div className="cursor-glow" style={{ left: glowPos.x, top: glowPos.y }} />

      <div className="dash-hero">
        <div className="ghost-text">INSIGHTS</div>
        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> AI-Powered · Gemini 3.5 Flash-Lite</div>
          <h1 className="hero-number" style={{ fontSize: "clamp(40px, 5.2vw, 68px)", margin: "10px 0 8px" }}>
            Future Projections
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.8s", maxWidth: 420 }}>
            Select a topic for AI-driven counseling based on your store's inventory and trend data.
          </p>
          <div className="ticker-row soft-in" style={{ animationDelay: "1s" }}>
            <div className="ticker-item"><span className="ticker-label">Modules</span><span className="ticker-value tabular">{projectionTopics.length}</span></div>
            <div className="ticker-item"><span className="ticker-label">Generated</span><span className="ticker-value tabular">{Object.keys(insights).length}</span></div>
            <div className="ticker-item"><span className="ticker-label">Access</span><span className="ticker-value">Owner only</span></div>
          </div>
        </div>
        <div className="dash-illustration"><ProjectionsIllustration /></div>
      </div>

      <div className="projection-grid">
        {projectionTopics.map((topic, i) => (
          <ProjectionCard
            key={topic.id}
            topic={topic}
            index={i}
            loading={loadingTopicId === topic.id}
            generated={!!insights[topic.id]}
            onOpen={() => handleOpen(topic.id)}
          />
        ))}
      </div>

      {activeTopic && (
        <ProjectionDetailPanel
          topic={activeTopic}
          insight={insights[activeTopic.id]}
          loading={loadingTopicId === activeTopic.id}
          onClose={() => setActiveTopicId(null)}
          onRegenerate={() => fetchInsight(activeTopic.id)}
        />
      )}
    </div>
  );
}

export const projectionsNavIcon = Sparkles;
