import { useEffect, useRef, useState } from "react";
import { Send, Sparkles, Trash2 } from "lucide-react";
import { PageCurtain } from "@/components/ui/PageCurtain";
import { useApiMutation } from "@/lib/use-api";
import { useChatStore } from "./chat-store";
import { chatApi } from "./chat-api";
import { ChatMessageView } from "./ChatMessageView";
import { SuggestedPrompts } from "./SuggestedPrompts";
import { AskShopScopeIllustration } from "./AskShopScopeIllustration";

export function AskShopScopePage() {
  const { messages, addMessage, updateMessage, clear } = useChatStore();
  const send = useApiMutation(chatApi.send);
  const [input, setInput] = useState("");
  const [glowPos, setGlowPos] = useState({ x: -300, y: -300 });
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function handleSend(text: string) {
    const trimmed = text.trim();
    if (!trimmed || send.isPending) return;

    const userId = `u-${Date.now()}`;
    addMessage({ id: userId, role: "user", text: trimmed });
    setInput("");

    // Keep each request compact as the in-memory conversation grows.
    const history = messages.slice(-20).map((m) => ({ role: m.role, text: m.text }));
    const res = await send.mutate({ message: trimmed, history });

    const assistantId = `a-${Date.now()}`;
    if (res) {
      addMessage({ id: assistantId, role: "assistant", text: res.reply, toolCalls: res.tool_calls, streaming: true });
    } else {
      addMessage({ id: assistantId, role: "assistant", text: "Something went wrong reaching the AI layer. Try again in a moment." });
    }
  }

  function handleStreamDone(id: string) {
    updateMessage(id, { streaming: false });
  }

  return (
    <div
      className="page-curtain-wrap ask-wrap"
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        setGlowPos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
      }}
    >
      <PageCurtain />
      <div className="cursor-glow" style={{ left: glowPos.x, top: glowPos.y }} />

      <div className="dash-hero" style={{ paddingBottom: 20 }}>
        <div className="ghost-text">ASK</div>
        <div className="dash-hero-text">
          <div className="hero-eyebrow"><span className="bar" /> Conversational · Live Data</div>
          <h1 className="hero-number ask-ai-title" style={{ fontSize: "clamp(36px, 4.6vw, 60px)", margin: "10px 0 8px" }}>
            ShopScope <span>AI</span>
          </h1>
          <p className="muted soft-in" style={{ fontSize: 13, animationDelay: "0.8s", maxWidth: 420 }}>
            Ask a plain-English question — the AI queries your store's live data to answer, not a canned script.
          </p>
        </div>
        <div className="dash-illustration"><AskShopScopeIllustration /></div>
      </div>

      <div className="ask-chat-shell">
        <div className="ask-chat-header">
          <span className="ask-chat-header-label"><Sparkles size={13} /> Conversation</span>
          {messages.length > 0 && (
            <button className="ask-clear-btn" onClick={clear}><Trash2 size={13} /> Clear</button>
          )}
        </div>

        <div className="ask-chat-scroll" ref={scrollRef}>
          {messages.length === 0 ? (
            <SuggestedPrompts onPick={handleSend} />
          ) : (
            messages.map((m) => (
              <ChatMessageView key={m.id} message={m} onStreamDone={() => handleStreamDone(m.id)} />
            ))
          )}
        </div>

        <form
          className="ask-input-row"
          onSubmit={(e) => { e.preventDefault(); handleSend(input); }}
        >
          <input
            className="input ask-input"
            placeholder="Ask about sales, stock, or spending…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={send.isPending}
          />
          <button type="submit" className="btn ask-send-btn" disabled={send.isPending || !input.trim()}>
            <Send size={15} />
          </button>
        </form>
      </div>
    </div>
  );
}
