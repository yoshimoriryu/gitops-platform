"use client";

import { useState, useTransition } from "react";
import type { User } from "@/lib/types";
import { deleteEstimateAction, submitEstimateAction } from "./actions";

export default function EstimateActions({
  estimateId,
  approvers,
}: {
  estimateId: number;
  approvers: User[];
}) {
  const [pending, startTransition] = useTransition();
  const [showSubmit, setShowSubmit] = useState(false);
  const [selectedApproverId, setSelectedApproverId] = useState<number | "">("");
  const [error, setError] = useState<string | null>(null);

  function handleDelete() {
    if (!confirm("Delete this estimate?")) return;
    setError(null);
    startTransition(async () => {
      const result = await deleteEstimateAction(estimateId);
      if (result?.error) setError(result.error);
    });
  }

  function handleSubmit() {
    if (!selectedApproverId) return;
    setError(null);
    startTransition(async () => {
      const result = await submitEstimateAction(estimateId, Number(selectedApproverId));
      if (result?.error) setError(result.error);
    });
  }

  return (
    <>
      <div className="flex gap-3">
        <button
          onClick={handleDelete}
          disabled={pending}
          className="btn-outline border-red-500/30 text-red-400 hover:bg-red-500/10"
        >
          {pending ? "Working…" : "Delete"}
        </button>
        <button onClick={() => setShowSubmit(true)} className="btn-primary" disabled={pending}>
          Submit for Approval
        </button>
      </div>
      {error && <p className="mt-3 text-sm text-red-400">{error}</p>}

      {showSubmit && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center px-4 z-50">
          <div className="card p-6 w-full max-w-sm space-y-4">
            <h2 className="text-lg font-semibold text-white">Submit for Approval</h2>
            <div>
              <label className="block text-xs text-white/40 mb-1.5">Select Approver</label>
              <select
                value={selectedApproverId}
                onChange={(e) => setSelectedApproverId(Number(e.target.value))}
                className="input"
              >
                <option value="" className="bg-sqe-navy">
                  — choose approver —
                </option>
                {approvers.map((a) => (
                  <option key={a.id} value={a.id} className="bg-sqe-navy">
                    {a.name ?? a.email}
                  </option>
                ))}
              </select>
            </div>
            {error && <p className="text-sm text-red-400">{error}</p>}
            <div className="flex gap-3 justify-end pt-1">
              <button onClick={() => setShowSubmit(false)} className="btn-outline" disabled={pending}>
                Cancel
              </button>
              <button
                onClick={handleSubmit}
                disabled={pending || !selectedApproverId}
                className="btn-primary"
              >
                {pending ? "Submitting…" : "Submit"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
