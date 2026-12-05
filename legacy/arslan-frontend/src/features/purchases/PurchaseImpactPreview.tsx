interface Props {
  currentStock: number;
  currentAvgCost: number;
  quantity: number;
  unitCost: number;
}

/** Live-updating panel: shows the weighted-average cost recalculation
 *  before the purchase is actually submitted, with an animated weighted
 *  bar (existing stock value vs incoming purchase value) and a before →
 *  after comparison. Recomputes on every keystroke via CSS transitions,
 *  not replay animations, so it stays smooth while typing. */
export function PurchaseImpactPreview({ currentStock, currentAvgCost, quantity, unitCost }: Props) {
  const hasInput = quantity > 0 && unitCost > 0;
  const newStock = currentStock + (hasInput ? quantity : 0);
  const newAvgCost = !hasInput
    ? currentAvgCost
    : currentStock === 0
    ? unitCost
    : (currentStock * currentAvgCost + quantity * unitCost) / newStock;

  const existingValue = currentStock * currentAvgCost;
  const incomingValue = hasInput ? quantity * unitCost : 0;
  const totalValue = existingValue + incomingValue || 1;
  const existingRatio = (existingValue / totalValue) * 100;
  const incomingRatio = (incomingValue / totalValue) * 100;

  const delta = newAvgCost - currentAvgCost;
  const deltaUp = delta > 0.001;
  const deltaDown = delta < -0.001;

  return (
    <div className="impact-preview">
      <div className="impact-preview-label">Live cost impact</div>

      <div className="impact-bar-track">
        <div className="impact-bar-segment impact-bar-existing" style={{ width: `${existingRatio}%` }} title="Existing stock value" />
        <div className="impact-bar-segment impact-bar-incoming" style={{ width: `${incomingRatio}%` }} title="Incoming purchase value" />
      </div>
      <div className="impact-bar-legend">
        <span><i className="dot dot-existing" /> Existing stock</span>
        <span><i className="dot dot-incoming" /> This purchase</span>
      </div>

      <div className="impact-compare">
        <div className="impact-compare-col">
          <span className="impact-compare-label">Current avg. cost</span>
          <span className="impact-compare-value tabular impact-old">{currentAvgCost.toFixed(2)}</span>
        </div>
        <div className="impact-arrow">→</div>
        <div className="impact-compare-col">
          <span className="impact-compare-label">New avg. cost</span>
          <span className={`impact-compare-value tabular impact-new ${hasInput ? "impact-new-active" : ""}`}>
            {newAvgCost.toFixed(2)}
          </span>
        </div>
      </div>

      {hasInput && (deltaUp || deltaDown) && (
        <div className={`impact-delta ${deltaUp ? "impact-delta-up" : "impact-delta-down"}`}>
          {deltaUp ? "▲" : "▼"} {Math.abs(delta).toFixed(2)} per unit
        </div>
      )}
    </div>
  );
}
