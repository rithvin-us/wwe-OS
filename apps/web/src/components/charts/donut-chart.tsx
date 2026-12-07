"use client";

import {
  Cell,
  Pie,
  PieChart as RechartsPieChart,
  ResponsiveContainer,
  Tooltip,
  chartPalette,
} from "@bop/charts";

export interface DonutChartDataItem {
  name: string;
  value: number;
  color?: string;
}

export interface DonutChartProps {
  data: DonutChartDataItem[];
  height?: number;
  centerTitle?: string;
  centerValue?: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  valueFormatter?: (val: any) => string;
  valuePrefix?: string;
  valueSuffix?: string;
  valueFormat?: "number" | "currency" | "percent";
}

export function DonutChartComponent({
  data,
  height = 200,
  centerTitle,
  centerValue,
  valueFormatter,
  valuePrefix,
  valueSuffix,
  valueFormat,
}: DonutChartProps) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const formatVal = (val: any) => {
    if (valueFormatter) {
      return valueFormatter(val);
    }
    const num = Number(val || 0);
    if (valueFormat === "currency") {
      return `₹${num.toLocaleString("en-IN")}`;
    }
    if (valueFormat === "percent") {
      return `${num}%`;
    }
    const str = Number.isNaN(num) ? String(val ?? "") : num.toLocaleString("en-IN");
    return `${valuePrefix || ""}${str}${valueSuffix ? ` ${valueSuffix}` : ""}`;
  };

  return (
    <div style={{ height }} className="relative flex items-center justify-center w-full">
      <ResponsiveContainer width="100%" height="100%">
        <RechartsPieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            innerRadius={50}
            outerRadius={72}
            paddingAngle={3}
            dataKey="value"
          >
            {data.map((entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={entry.color || chartPalette[index % chartPalette.length]}
              />
            ))}
          </Pie>
          <Tooltip
            contentStyle={{
              backgroundColor: "var(--card)",
              borderColor: "var(--border)",
              borderRadius: "var(--radius-lg)",
              fontSize: "12px",
              boxShadow: "var(--shadow-md)",
            }}
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            formatter={(value: any, name: any) => [formatVal(value), String(name)]}
          />
        </RechartsPieChart>
      </ResponsiveContainer>

      {(centerTitle || centerValue) && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          {centerValue && (
            <span className="mb-0.5 font-mono text-base font-semibold leading-none text-foreground tabular-nums">
              {centerValue}
            </span>
          )}
          {centerTitle && (
            <span className="max-w-20 text-xs leading-tight text-muted-foreground">
              {centerTitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
