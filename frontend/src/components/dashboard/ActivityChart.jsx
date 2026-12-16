import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useReducedMotion } from "../../useReducedMotion";
import ChartTooltip from "./ChartTooltip";
import { CHART } from "./chartTheme";

// Applications marked as applied per month (real applied dates only).
function ActivityChart({ months }) {
  const reducedMotion = useReducedMotion();

  return (
    <>
      <div className="chart-frame" aria-hidden="true">
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={months} margin={{ top: 20, right: 8, bottom: 0, left: -16 }} accessibilityLayer={false}>
            <CartesianGrid vertical={false} stroke={CHART.grid} />
            <XAxis
              dataKey="label"
              tickLine={false}
              axisLine={{ stroke: CHART.axis }}
              tick={{ fill: CHART.text, fontSize: 12 }}
              interval={months.length > 8 ? "preserveStartEnd" : 0}
            />
            <YAxis
              allowDecimals={false}
              tickLine={false}
              axisLine={false}
              width={40}
              tick={{ fill: CHART.text, fontSize: 12 }}
            />
            <Tooltip
              cursor={{ fill: CHART.cursor }}
              content={<ChartTooltip labelKey="fullLabel" unit="application" />}
              isAnimationActive={false}
            />
            <Bar dataKey="count" fill={CHART.bar} radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={!reducedMotion}>
              <LabelList
                dataKey="count"
                position="top"
                fill={CHART.textStrong}
                fontSize={12}
                fontWeight={600}
                formatter={(value) => (value > 0 ? value : "")}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <table className="sr-only">
        <caption>Applications marked as applied, per month</caption>
        <thead>
          <tr>
            <th scope="col">Month</th>
            <th scope="col">Applications</th>
          </tr>
        </thead>
        <tbody>
          {months.map((month) => (
            <tr key={month.key}>
              <th scope="row">{month.fullLabel}</th>
              <td>{month.count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

export default ActivityChart;
