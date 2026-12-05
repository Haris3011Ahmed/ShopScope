import { CheckCircle2, XCircle, AlertTriangle, Lightbulb, X, RefreshCw, FileDown } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { ThinkingLoader } from "@/components/ui/ThinkingLoader";
import { ActionChecklist } from "./ActionChecklist";
import type { ProjectionTopic } from "./projectionTopics";
import type { ProjectionInsight } from "./api";

interface ProjectionDetailPanelProps {
  topic: ProjectionTopic;
  insight: ProjectionInsight | undefined;
  loading: boolean;
  onClose: () => void;
  onRegenerate: () => void;
}

export function ProjectionDetailPanel({ topic, insight, loading, onClose, onRegenerate }: ProjectionDetailPanelProps) {
  const Icon = topic.icon;

  function handleExportPdf() {
    if (!insight) return;

    const reportWindow = window.open("", "_blank");
    if (!reportWindow) return;

    const escapeHtml = (value: string) => value.replace(/[&<>\"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      "\"": "&quot;",
      "'": "&#39;",
    })[character]!);
    const list = (items: string[]) => items.length
      ? `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`
      : "<p>None</p>";

    reportWindow.document.write(`<!doctype html><html><head><title>${escapeHtml(topic.label)} - AI Insight</title>
      <style>
        body{font:14px/1.55 Arial,sans-serif;color:#172033;max-width:780px;margin:48px auto;padding:0 28px}
        h1{font-size:26px;margin:0 0 6px}h2{font-size:16px;margin:26px 0 8px;color:#34415a}
        .eyebrow{font-size:11px;text-transform:uppercase;letter-spacing:.12em;color:#68758d}
        .summary{font-size:16px;padding:16px 18px;background:#f3f6fa;border-left:3px solid #667eea;margin:22px 0}
        ul{padding-left:22px}li{margin:6px 0}.action{padding:12px 0;border-bottom:1px solid #e3e7ee}
        .meta{color:#566178;font-size:12px}@media print{body{margin:20px auto;padding:0}}
      </style></head><body>
      <div class="eyebrow">AI Insight</div><h1>${escapeHtml(topic.label)}</h1>
      <div class="meta">Generated ${new Date().toLocaleDateString()}</div>
      <div class="summary">${escapeHtml(insight.summary)}</div>
      <h2>Strengths</h2>${list(insight.strengths)}
      <h2>Weaknesses</h2>${list(insight.weaknesses)}
      <h2>Points of Concern</h2>${list(insight.points_of_concern)}
      <h2>Opportunities</h2>${list(insight.opportunities)}
      <h2>Recommended Actions</h2>${insight.actions.length ? insight.actions.map((item) =>
        `<div class="action"><strong>${escapeHtml(item.action)}</strong><p>${escapeHtml(item.rationale)}</p><div class="meta">Estimated impact: ${escapeHtml(item.estimated_impact)} · Confidence: ${Math.round(item.confidence_score * 100)}%</div></div>`
      ).join("") : "<p>None</p>"}
      <script>window.onload=()=>{window.focus();window.print()}</script></body></html>`);
    reportWindow.document.close();
  }

  return (
    <div className="drawer-overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="drawer-panel">
        <div className="drawer-header">
          <div className="drawer-header-icon"><Icon size={20} /></div>
          <div>
            <div className="drawer-eyebrow">AI Insight</div>
            <h2 className="drawer-title">{topic.label}</h2>
          </div>
          <button className="modal-close" style={{ position: "static", marginLeft: "auto" }} onClick={onClose}><X size={18} /></button>
        </div>

        <div className="drawer-body">
          {loading ? (
            <div className="drawer-loading-wrap"><ThinkingLoader label="Analyzing your store's data" /></div>
          ) : !insight ? (
            <p className="muted">No insight generated yet.</p>
          ) : (
            <>
              <blockquote className="insight-summary">{insight.summary}</blockquote>

              <div className="grid-2" style={{ marginBottom: 20 }}>
                <div>
                  <div className="insight-section-label insight-good"><CheckCircle2 size={14} /> Strengths</div>
                  <ul className="insight-list">
                    {insight.strengths.map((s, i) => <li key={i} style={{ animationDelay: `${i * 0.05}s` }}>{s}</li>)}
                  </ul>
                </div>
                <div>
                  <div className="insight-section-label insight-bad"><XCircle size={14} /> Weaknesses</div>
                  <ul className="insight-list">
                    {insight.weaknesses.map((s, i) => <li key={i} style={{ animationDelay: `${i * 0.05}s` }}>{s}</li>)}
                  </ul>
                </div>
              </div>

              <div className="insight-section-label insight-warn"><AlertTriangle size={14} /> Points of Concern</div>
              <ul className="insight-list" style={{ marginBottom: 20 }}>
                {insight.points_of_concern.map((s, i) => <li key={i} style={{ animationDelay: `${i * 0.05}s` }}>{s}</li>)}
              </ul>

              <div className="insight-section-label insight-opp"><Lightbulb size={14} /> Opportunities</div>
              <ul className="insight-list" style={{ marginBottom: 24 }}>
                {insight.opportunities.map((s, i) => <li key={i} style={{ animationDelay: `${i * 0.05}s` }}>{s}</li>)}
              </ul>

              <h3 style={{ fontSize: 15, fontWeight: 700, marginBottom: 12 }}>Recommended actions</h3>
              <ActionChecklist actions={insight.actions} />
            </>
          )}
        </div>

        <div className="drawer-footer">
          <Button variant="outline" onClick={onRegenerate} disabled={loading}><RefreshCw size={14} /> Regenerate</Button>
          <Button variant="outline" onClick={handleExportPdf} disabled={loading || !insight}>
            <FileDown size={14} /> Export PDF
          </Button>
        </div>
      </div>
    </div>
  );
}
