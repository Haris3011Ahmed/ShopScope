import { Brain } from "lucide-react";

/** Distinct "AI is working" motif — a rotating ring around a brain icon
 *  plus three pulsing dots. Used wherever a Gemini call is in flight;
 *  intentionally NOT a reused burst/checkmark, since generating takes
 *  real seconds and looks nothing like an instant confirmation. */
export function ThinkingLoader({ label = "Thinking" }: { label?: string }) {
  return (
    <div className="thinking-loader">
      <div className="thinking-ring-wrap">
        <div className="thinking-ring" />
        <Brain size={20} className="thinking-brain" />
      </div>
      <span className="thinking-label">
        {label}
        <span className="thinking-dot">.</span>
        <span className="thinking-dot">.</span>
        <span className="thinking-dot">.</span>
      </span>
    </div>
  );
}
