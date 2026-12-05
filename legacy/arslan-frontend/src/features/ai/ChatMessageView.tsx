import { Sparkles, User } from "lucide-react";
import { useTypewriter } from "@/lib/use-typewriter";
import { ToolCallChip } from "./ToolCallChip";
import { TypingDots } from "./TypingDots";
import type { ChatMessage } from "./chat-store";

export function ChatMessageView({ message, onStreamDone }: { message: ChatMessage; onStreamDone?: () => void }) {
  const isUser = message.role === "user";
  const toolCalls = message.toolCalls ?? [];
  const allChipsDelay = toolCalls.length * 750 + 150;

  const typed = useTypewriter(
    !isUser && message.streaming ? message.text : message.text,
    13,
    message.streaming ? onStreamDone : undefined
  );

  return (
    <div className={`chat-row ${isUser ? "chat-row-user" : "chat-row-assistant"}`}>
      {!isUser && <div className="chat-avatar chat-avatar-ai"><Sparkles size={14} /></div>}
      <div className={`chat-bubble ${isUser ? "chat-bubble-user" : "chat-bubble-assistant"}`}>
        {!isUser && toolCalls.map((call, i) => (
          <ToolCallChip key={call.name + i} call={call} revealDelay={i * 750} />
        ))}
        {!isUser && message.streaming && toolCalls.length > 0 ? (
          <div className="chat-text" style={{ animationDelay: `${allChipsDelay}ms` }}>
            <DelayedTypewriter fullText={message.text} delayMs={allChipsDelay} onDone={onStreamDone} />
          </div>
        ) : !isUser && message.streaming ? (
          <p className="chat-text">{typed || <TypingDots />}</p>
        ) : (
          <p className="chat-text">{message.text}</p>
        )}
      </div>
      {isUser && <div className="chat-avatar chat-avatar-user"><User size={14} /></div>}
    </div>
  );
}

/** Waits for tool chips to finish resolving before the typewriter starts,
 *  so the reply text never appears before the data it's citing has
 *  visibly "arrived". */
function DelayedTypewriter({ fullText, delayMs, onDone }: { fullText: string; delayMs: number; onDone?: () => void }) {
  const text = useDelayedText(fullText, delayMs);
  const typed = useTypewriter(text, 13, text ? onDone : undefined);
  if (!text) return <TypingDots />;
  return <p style={{ margin: 0 }}>{typed}</p>;
}

function useDelayedText(fullText: string, delayMs: number) {
  const [ready, setReady] = useState(false);
  useEffectOnce(() => {
    const t = setTimeout(() => setReady(true), delayMs);
    return () => clearTimeout(t);
  });
  return ready ? fullText : "";
}

// tiny local helpers to avoid importing React namespace repeatedly
import { useEffect as useEffectOnce, useState } from "react";
