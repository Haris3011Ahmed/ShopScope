interface StockGaugeProps {
  quantity: number;
  threshold: number;
}

/** Visual stock-health bar instead of a bare number. Fill ratio is relative
 *  to 3x the low-stock threshold (a reasonable "healthy" ceiling), clamped
 *  to 100%. Color shifts from danger -> warning -> success as stock clears
 *  the threshold. */
export function StockGauge({ quantity, threshold }: StockGaugeProps) {
  const healthyCeiling = Math.max(threshold * 3, 1);
  const ratio = Math.max(0, Math.min(1, quantity / healthyCeiling));
  const state = quantity <= threshold ? "danger" : quantity <= threshold * 1.5 ? "warning" : "success";

  return (
    <div className="stock-gauge">
      <div className="stock-gauge-track">
        <div className={`stock-gauge-fill stock-gauge-${state}`} style={{ width: `${ratio * 100}%` }} />
      </div>
      <span className="tabular stock-gauge-label">{quantity}</span>
    </div>
  );
}
