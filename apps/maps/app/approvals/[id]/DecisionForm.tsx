"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { decideAction } from "./actions";

export default function DecisionForm({ approvalId }: { approvalId: number }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [decision, setDecision] = useState<"approved" | "rejected" | null>(null);
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);

  function handleConfirm() {
    if (!decision) return;
    setError(null);
    startTransition(async () => {
      const result = await decideAction(approvalId, decision, comment);
      if (result.error) {
        setError(result.error);
        return;
      }
      router.refresh();
    });
  }

  return (
    <div className="card p-6 mb-6 space-y-4">
      <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest">
        Your Decision
      </h2>
      <div className="grid grid-cols-2 gap-3">
        <button
          onClick={() => setDecision("approved")}
          className={`py-3 rounded-lg text-sm font-medium border transition-colors ${
            decision === "approved"
              ? "border-green-500 bg-green-500/10 text-green-400"
              : "border-sqe-border text-white/40 hover:border-green-500/40"
          }`}
        >
          ✓ Approve
        </button>
        <button
          onClick={() => setDecision("rejected")}
          className={`py-3 rounded-lg text-sm font-medium border transition-colors ${
            decision === "rejected"
              ? "border-red-500 bg-red-500/10 text-red-400"
              : "border-sqe-border text-white/40 hover:border-red-500/40"
          }`}
        >
          ✕ Reject
        </button>
      </div>
      {decision === "rejected" && (
        <textarea
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Comment (required for rejection)"
          rows={3}
          className="input resize-none"
        />
      )}
      {error && <p className="text-sm text-red-400">{error}</p>}
      <button
        onClick={handleConfirm}
        disabled={!decision || pending}
        className="btn-primary"
      >
        {pending ? "Submitting…" : "Confirm Decision"}
      </button>
    </div>
  );
}
