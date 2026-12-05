import { TrendingDown, DollarSign, Boxes, Receipt } from "lucide-react";

const PROMPTS = [
  { icon: TrendingDown, text: "Which products are losing demand?" },
  { icon: Boxes, text: "What's running low on stock right now?" },
  { icon: DollarSign, text: "What's our revenue by category?" },
  { icon: Receipt, text: "How much have we spent on expenses this month?" },
];

export function SuggestedPrompts({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="suggested-prompts">
      {PROMPTS.map((p, i) => {
        const Icon = p.icon;
        return (
          <button key={p.text} className="suggested-prompt-card" style={{ animationDelay: `${i * 0.06}s` }} onClick={() => onPick(p.text)}>
            <Icon size={16} />
            <span>{p.text}</span>
          </button>
        );
      })}
    </div>
  );
}
