"use client";
import { Input, Select } from "@/components/ui";

export type Range = { preset: string; from: string; to: string };
export const defaultRange: Range = { preset: "today", from: "", to: "" };
export const rangeParams = (r: Range) => (r.preset === "custom" ? { preset: "custom", from: r.from, to: r.to } : { preset: r.preset });

export default function RangeFilter({ value, onChange }: { value: Range; onChange: (r: Range) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Select aria-label="Date range" className="w-44" value={value.preset} onChange={(e) => onChange({ ...value, preset: e.target.value })}>
        <option value="today">Today</option><option value="yesterday">Yesterday</option><option value="last_7_days">Last 7 days</option>
        <option value="last_30_days">Last 30 days</option><option value="this_month">This month</option><option value="custom">Custom range</option>
      </Select>
      {value.preset === "custom" && <>
        <Input aria-label="From date" type="date" className="w-40" value={value.from} onChange={(e) => onChange({ ...value, from: e.target.value })} />
        <Input aria-label="To date" type="date" className="w-40" value={value.to} onChange={(e) => onChange({ ...value, to: e.target.value })} />
      </>}
    </div>
  );
}
