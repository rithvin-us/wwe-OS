/* eslint-disable @typescript-eslint/no-explicit-any */
export type ChartDataRecord = Record<string, any>;

const COMPACT = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 });

/** Axis ticks in Indian short form ("45K", "12.3L") so long rupee figures
 * fit beside the chart instead of being clipped. */
export function compactTick(value: number | string): string {
  const num = Number(value);
  return Number.isNaN(num) ? String(value) : COMPACT.format(num);
}
