interface AnimatedNumberProps {
  text: string;
  startDelay?: number;
  step?: number;
  className?: string;
}

/** Per-character stagger reveal for small inline numbers (cart totals,
 *  counters). Pass a changing `key` prop from the caller to replay it
 *  whenever the underlying value changes. */
export function AnimatedNumber({ text, startDelay = 0, step = 0.035, className = "" }: AnimatedNumberProps) {
  return (
    <span className={className}>
      {text.split("").map((ch, i) => (
        <span key={i} className="digit-sm" style={{ animationDelay: `${startDelay + i * step}s` }}>{ch}</span>
      ))}
    </span>
  );
}
