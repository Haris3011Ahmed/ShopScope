import { useEffect, useState } from "react";

/** Character-by-character reveal for assistant text, mirroring the
 *  per-character stagger technique used elsewhere, but driven by a
 *  JS interval since chat text is variable-length and arrives at once
 *  (unlike the fixed hero numbers, which use CSS animation-delay). */
export function useTypewriter(fullText: string, speedMs = 14, onDone?: () => void) {
  const [display, setDisplay] = useState("");

  useEffect(() => {
    setDisplay("");
    let i = 0;
    const interval = setInterval(() => {
      i += 1;
      setDisplay(fullText.slice(0, i));
      if (i >= fullText.length) {
        clearInterval(interval);
        onDone?.();
      }
    }, speedMs);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fullText]);

  return display;
}
