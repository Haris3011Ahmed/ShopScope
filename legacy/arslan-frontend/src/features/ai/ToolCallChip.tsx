import { useEffect, useState } from "react";
import { Loader2, CheckCircle2, Database } from "lucide-react";
import type { ToolCall } from "./chat-store";

interface ToolCallChipProps {
  call: ToolCall;
  revealDelay: number;
}

/** Shows the exact function Gemini decided to invoke (name + a plain
 *  description), transitioning from "calling" to "found" — this chip is
 *  the whole point of the page: making tool use visible rather than
 *  hiding the mechanism behind a generic "thinking" spinner. */
export function ToolCallChip({ call, revealDelay }: ToolCallChipProps) {
  const [visible, setVisible] = useState(false);
  const [resolved, setResolved] = useState(false);

  useEffect(() => {
    const showTimer = setTimeout(() => setVisible(true), revealDelay);
    const resolveTimer = setTimeout(() => setResolved(true), revealDelay + 650);
    return () => { clearTimeout(showTimer); clearTimeout(resolveTimer); };
  }, [revealDelay]);

  if (!visible) return null;

  return (
    <div className={`tool-call-chip ${resolved ? "resolved" : ""}`}>
      <div className="tool-call-icon">
        {resolved ? <CheckCircle2 size={13} /> : <Loader2 size={13} className="spin-icon" />}
      </div>
      <div className="tool-call-body">
        <span className="tool-call-name"><Database size={11} /> {call.name}()</span>
        <span className="tool-call-status">{resolved ? call.resultSummary : "Querying live store data…"}</span>
      </div>
    </div>
  );
}
