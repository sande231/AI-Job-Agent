import { countLabel } from "../../text";

// Tooltip for both charts: the category and its count in words.
function ChartTooltip({ active, payload, unit = "application", labelKey }) {
  if (!active || !payload?.length) {
    return null;
  }

  const row = payload[0].payload || {};

  return (
    <div className="chart-tooltip">
      <span className="chart-tooltip-label">{row[labelKey]}</span>
      <span className="chart-tooltip-value">{countLabel(payload[0].value, unit)}</span>
    </div>
  );
}

export default ChartTooltip;
