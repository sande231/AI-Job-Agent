import { Bar, BarChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useReducedMotion } from "../../useReducedMotion";
import ChartTooltip from "./ChartTooltip";
import { CHART } from "./chartTheme";

// The count after each bar - also "0", so an empty status is visible.
function CountLabel({ x = 0, y = 0, width = 0, height = 0, value }) {
  return (
    <text
      x={x + width + 8}
      y={y + height / 2}
      dominantBaseline="central"
      fill={CHART.textStrong}
      fontSize={12}
      fontWeight={600}
    >
      {value}
    </text>
  );
}

// Applications per status, in lifecycle order (one hue; counts are
// written next to each bar). Clicking a bar opens Applications.
// Screen readers get the same numbers as a table.
function PipelineChart({ rows, onOpen }) {
  const reducedMotion = useReducedMotion();

  return (
    <>
      <div className="chart-frame" aria-hidden="true">
        <ResponsiveContainer width="100%" height={rows.length * 32 + 8}>
          <BarChart
            data={rows}
            layout="vertical"
            margin={{ top: 4, right: 36, bottom: 4, left: 0 }}
            barCategoryGap={8}
            accessibilityLayer={false}
          >
            <XAxis type="number" allowDecimals={false} hide />
            <YAxis
              type="category"
              dataKey="status"
              width={92}
              tickLine={false}
              axisLine={false}
              tick={{ fill: CHART.text, fontSize: 13 }}
            />
            <Tooltip
              cursor={{ fill: CHART.cursor }}
              content={<ChartTooltip labelKey="status" unit="application" />}
              isAnimationActive={false}
            />
            <Bar
              dataKey="count"
              fill={CHART.bar}
              radius={[0, 4, 4, 0]}
              maxBarSize={16}
              minPointSize={2}
              isAnimationActive={!reducedMotion}
              onClick={onOpen}
              cursor="pointer"
              activeBar={{ fill: CHART.barHover }}
            >
              <LabelList dataKey="count" content={CountLabel} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <table className="sr-only">
        <caption>Applications by status</caption>
        <thead>
          <tr>
            <th scope="col">Status</th>
            <th scope="col">Applications</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.status}>
              <th scope="row">{row.status}</th>
              <td>{row.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

export default PipelineChart;
