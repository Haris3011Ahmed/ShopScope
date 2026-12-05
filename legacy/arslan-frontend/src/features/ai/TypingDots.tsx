/** Classic three-dot chat typing indicator — deliberately distinct from
 *  ThinkingLoader (used on Projections), since this is a quick, familiar
 *  "composing a reply" cue rather than a multi-second generation wait. */
export function TypingDots() {
  return (
    <div className="typing-dots">
      <span /><span /><span />
    </div>
  );
}
