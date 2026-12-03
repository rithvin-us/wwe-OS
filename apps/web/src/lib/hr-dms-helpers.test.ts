import { afterEach, describe, expect, it, vi } from "vitest";

import { formatFileSize } from "@/lib/dms-constants";
import { currentPeriod, periodFromParams } from "@/lib/hr-constants";

describe("formatFileSize", () => {
  it.each([
    [0, "0 B"],
    [1023, "1023 B"],
    [1024, "1 KB"],
    [1536, "2 KB"],
    [1024 * 1024, "1.0 MB"],
    [5.25 * 1024 * 1024, "5.3 MB"],
  ])("%i bytes is %s", (bytes, label) => {
    expect(formatFileSize(bytes)).toBe(label);
  });
});

describe("periodFromParams", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("reads a valid year and month", () => {
    expect(periodFromParams({ year: "2026", month: "7" })).toEqual({ year: 2026, month: 7 });
  });

  it("falls back to this month for missing or out-of-range values", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date(2026, 11, 4));
    expect(currentPeriod()).toEqual({ year: 2026, month: 12 });
    expect(periodFromParams({})).toEqual({ year: 2026, month: 12 });
    expect(periodFromParams({ year: "1999", month: "13" })).toEqual({ year: 2026, month: 12 });
    expect(periodFromParams({ year: "abc", month: "0" })).toEqual({ year: 2026, month: 12 });
  });
});
