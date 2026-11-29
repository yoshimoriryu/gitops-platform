"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { formatIDR, type Multiplier, type RateCatalog } from "@/lib/types";
import { createEstimateAction } from "./actions";

const SENIORITY = ["junior", "mid", "senior", "lead"] as const;

interface LineItemRow {
  role_name: string;
  seniority: string;
  hours: number;
}

const emptyRow = (): LineItemRow => ({ role_name: "", seniority: "mid", hours: 0 });

export default function CreateEstimateForm({
  catalog,
  multipliers,
}: {
  catalog: RateCatalog[];
  multipliers: Multiplier[];
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [projectName, setProjectName] = useState("");
  const [clientName, setClientName] = useState("");
  const [lineItems, setLineItems] = useState<LineItemRow[]>([emptyRow()]);
  const [selectedMultiplierIds, setSelectedMultiplierIds] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);

  const roleNames = [...new Set(catalog.map((c) => c.role_name))];

  const rateFor = (role_name: string, seniority: string) =>
    catalog.find((c) => c.role_name === role_name && c.seniority === seniority)?.rate_idr ?? 0;

  const subtotal = lineItems.reduce(
    (sum, li) => sum + li.hours * rateFor(li.role_name, li.seniority),
    0
  );
  const total =
    subtotal +
    selectedMultiplierIds.reduce((sum, mid) => {
      const m = multipliers.find((m) => m.id === mid);
      return sum + (m ? Math.round(subtotal * m.factor) : 0);
    }, 0);

  function updateRow(i: number, patch: Partial<LineItemRow>) {
    setLineItems((rows) => rows.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));
  }

  function toggleMultiplier(id: number) {
    setSelectedMultiplierIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    startTransition(async () => {
      const result = await createEstimateAction({
        project_name: projectName,
        client_name: clientName,
        line_items: lineItems.filter((li) => li.role_name && li.hours > 0),
        multiplier_ids: selectedMultiplierIds,
      });
      if (result.error) {
        setError(result.error);
        return;
      }
      router.push(`/estimates/${result.id}`);
    });
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
      <div className="flex items-center gap-3 mb-8">
        <Link href="/dashboard" className="text-white/30 hover:text-white text-sm transition-colors">
          ← Dashboard
        </Link>
      </div>
      <h1 className="text-2xl font-bold text-white mb-8">New Estimate</h1>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="card p-4 sm:p-6">
          <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest mb-4">
            Project Details
          </h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Project Name</label>
              <input
                required
                value={projectName}
                onChange={(e) => setProjectName(e.target.value)}
                className="input"
                placeholder="e.g. Mobile Banking App"
              />
            </div>
            <div>
              <label className="block text-xs text-white/50 mb-1.5">Client</label>
              <input
                required
                value={clientName}
                onChange={(e) => setClientName(e.target.value)}
                className="input"
                placeholder="e.g. PT Bank Mandiri"
              />
            </div>
          </div>
        </div>

        <div className="card p-4 sm:p-6">
          <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest mb-4">
            Line Items
          </h2>
          <div className="space-y-4 sm:space-y-3">
            {/* Column headers — visible only at md+ where rows are a grid. */}
            <div className="hidden md:grid md:grid-cols-[1fr_140px_100px_140px_32px] gap-3 text-xs text-white/30 uppercase tracking-wide px-1">
              <span>Role</span>
              <span>Seniority</span>
              <span>Hours</span>
              <span className="text-right">Subtotal</span>
              <span />
            </div>
            {lineItems.map((li, i) => (
              <div
                key={i}
                className="grid grid-cols-2 gap-3 items-end md:grid-cols-[1fr_140px_100px_140px_32px] md:items-center border-t border-sqe-border pt-4 md:border-0 md:pt-0 first:border-0 first:pt-0"
              >
                <label className="col-span-2 md:col-span-1 flex flex-col gap-1">
                  <span className="text-xs text-white/30 uppercase tracking-wide md:hidden">Role</span>
                  <select
                    value={li.role_name}
                    onChange={(e) => updateRow(i, { role_name: e.target.value })}
                    className="input"
                  >
                    <option value="" className="bg-sqe-navy">
                      Select role…
                    </option>
                    {roleNames.map((r) => (
                      <option key={r} value={r} className="bg-sqe-navy">
                        {r}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-white/30 uppercase tracking-wide md:hidden">Seniority</span>
                  <select
                    value={li.seniority}
                    onChange={(e) => updateRow(i, { seniority: e.target.value })}
                    className="input"
                  >
                    {SENIORITY.map((s) => (
                      <option key={s} value={s} className="bg-sqe-navy">
                        {s}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="flex flex-col gap-1">
                  <span className="text-xs text-white/30 uppercase tracking-wide md:hidden">Hours</span>
                  <input
                    type="number"
                    min={0}
                    value={li.hours}
                    onChange={(e) => updateRow(i, { hours: Number(e.target.value) })}
                    placeholder="0"
                    className="input"
                  />
                </label>
                <div className="col-span-2 md:col-span-1 flex items-center justify-between md:justify-end gap-3">
                  <span className="text-xs text-white/30 uppercase tracking-wide md:hidden">Subtotal</span>
                  <span className="text-right text-sm font-mono text-white/50">
                    {li.role_name && li.hours > 0
                      ? formatIDR(li.hours * rateFor(li.role_name, li.seniority))
                      : "—"}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setLineItems((rows) => rows.filter((_, idx) => idx !== i))}
                  disabled={lineItems.length === 1}
                  className="col-span-2 md:col-span-1 text-sm md:text-lg text-white/40 hover:text-red-400 transition-colors disabled:opacity-30 leading-none self-end md:self-center justify-self-end"
                  aria-label="Remove row"
                >
                  <span className="md:hidden">Remove row</span>
                  <span className="hidden md:inline">×</span>
                </button>
              </div>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setLineItems((r) => [...r, emptyRow()])}
            className="mt-4 text-sm text-sqe-blue hover:underline"
          >
            + Add row
          </button>
        </div>

        {multipliers.length > 0 && (
          <div className="card p-4 sm:p-6">
            <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest mb-4">
              Multipliers
            </h2>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {multipliers.map((m) => (
                <label
                  key={m.id}
                  className={`flex items-center gap-3 p-3 rounded-lg border cursor-pointer transition-colors ${
                    selectedMultiplierIds.includes(m.id)
                      ? "border-sqe-blue/50 bg-sqe-blue/5"
                      : "border-sqe-border hover:border-white/20"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={selectedMultiplierIds.includes(m.id)}
                    onChange={() => toggleMultiplier(m.id)}
                    className="accent-sqe-blue"
                  />
                  <div className="min-w-0">
                    <p className="text-sm text-white font-medium">{m.name}</p>
                    {m.description && <p className="text-xs text-white/30 truncate">{m.description}</p>}
                  </div>
                  <span
                    className={`ml-auto text-xs font-mono font-semibold shrink-0 ${
                      m.factor >= 0 ? "text-yellow-400" : "text-green-400"
                    }`}
                  >
                    {m.factor >= 0 ? "+" : ""}
                    {(m.factor * 100).toFixed(0)}%
                  </span>
                </label>
              ))}
            </div>
          </div>
        )}

        <div className="card p-4 sm:p-6">
          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-white/40">
              <span>Subtotal</span>
              <span className="font-mono">{formatIDR(subtotal)}</span>
            </div>
            {selectedMultiplierIds.map((mid) => {
              const m = multipliers.find((m) => m.id === mid);
              if (!m) return null;
              const adj = Math.round(subtotal * m.factor);
              return (
                <div key={mid} className="flex justify-between text-xs text-white/30">
                  <span>{m.name}</span>
                  <span
                    className={`font-mono ${m.factor >= 0 ? "text-yellow-400/60" : "text-green-400/60"}`}
                  >
                    {m.factor >= 0 ? "+" : ""}
                    {formatIDR(adj)}
                  </span>
                </div>
              );
            })}
            <div className="flex justify-between text-white font-bold text-lg pt-2 border-t border-sqe-border">
              <span>Total</span>
              <span className="font-mono gradient-text">{formatIDR(total)}</span>
            </div>
          </div>
        </div>

        {error && <p className="text-sm text-red-400">{error}</p>}

        <div className="flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">
          <Link href="/dashboard" className="btn-outline text-center">
            Cancel
          </Link>
          <button type="submit" disabled={pending} className="btn-primary">
            {pending ? "Saving…" : "Save Estimate"}
          </button>
        </div>
      </form>
    </div>
  );
}
