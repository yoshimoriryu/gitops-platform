import Link from "next/link";
import { notFound } from "next/navigation";
import Navbar from "@/components/Navbar";
import { ApiError, estimatesApi, usersApi } from "@/lib/api";
import { formatDate, formatIDR, type EstimateStatus } from "@/lib/types";
import { requireUser } from "@/lib/auth";
import EstimateActions from "./EstimateActions";

const STATUS_STYLE: Record<EstimateStatus, string> = {
  draft: "bg-white/5 text-white/40 border border-white/10",
  submitted: "bg-yellow-500/10 text-yellow-300 border border-yellow-500/20",
  approved: "bg-green-500/10 text-green-400 border border-green-500/20",
  rejected: "bg-red-500/10 text-red-400 border border-red-500/20",
};

export default async function EstimateDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const user = await requireUser(["pm"]);

  let estimate;
  try {
    estimate = await estimatesApi.get(Number(id));
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }

  const approvers = estimate.status === "draft" ? await usersApi.listApprovers().catch(() => []) : [];

  return (
    <div className="min-h-screen bg-sqe-navy">
      <Navbar user={user} />
      <div className="max-w-4xl mx-auto px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <Link
          href="/dashboard"
          className="text-white/30 hover:text-white text-sm transition-colors mb-6 inline-block"
        >
          ← Dashboard
        </Link>

        <div className="flex items-start justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-white">{estimate.project_name}</h1>
            <p className="text-white/40 text-sm mt-1">{estimate.client_name}</p>
          </div>
          <span className={`px-3 py-1 rounded-full text-xs font-medium ${STATUS_STYLE[estimate.status]}`}>
            {estimate.status}
          </span>
        </div>

        {(estimate.status === "rejected" || estimate.status === "approved") && (
          <div
            className={`card p-5 mb-5 ${
              estimate.status === "rejected"
                ? "border-red-500/20 bg-red-500/5"
                : "border-green-500/20 bg-green-500/5"
            }`}
          >
            <div className="flex items-baseline justify-between mb-1">
              <h2
                className={`text-sm font-semibold ${
                  estimate.status === "rejected" ? "text-red-400" : "text-green-400"
                }`}
              >
                {estimate.status === "rejected" ? "Rejected" : "Approved"}
                {estimate.approver_name ? ` by ${estimate.approver_name}` : ""}
              </h2>
              {estimate.approval_decided_at && (
                <span className="text-xs text-white/30">
                  {formatDate(estimate.approval_decided_at)}
                </span>
              )}
            </div>
            {estimate.approval_comment ? (
              <p className="text-sm text-white/70 whitespace-pre-wrap">
                {estimate.approval_comment}
              </p>
            ) : (
              <p className="text-sm text-white/30 italic">
                {estimate.status === "rejected"
                  ? "No reason provided."
                  : "Approved without comment."}
              </p>
            )}
          </div>
        )}

        <div className="card mb-5">
          <div className="px-5 py-3 border-b border-sqe-border">
            <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest">Line Items</h2>
          </div>
          <div className="overflow-x-auto">
          <table className="w-full text-sm min-w-[560px]">
            <thead>
              <tr className="border-b border-sqe-border text-white/30 text-xs uppercase tracking-wide">
                <th className="px-5 py-3 text-left font-medium">Role</th>
                <th className="px-5 py-3 text-left font-medium">Seniority</th>
                <th className="px-5 py-3 text-right font-medium">Hours</th>
                <th className="px-5 py-3 text-right font-medium">Rate</th>
                <th className="px-5 py-3 text-right font-medium">Subtotal</th>
              </tr>
            </thead>
            <tbody>
              {estimate.line_items.map((li, i) => (
                <tr
                  key={li.id}
                  className={i < estimate.line_items.length - 1 ? "border-b border-sqe-border" : ""}
                >
                  <td className="px-5 py-3 text-white">{li.role_name}</td>
                  <td className="px-5 py-3 text-white/50 capitalize">{li.seniority}</td>
                  <td className="px-5 py-3 text-right font-mono text-white/70">{li.hours}</td>
                  <td className="px-5 py-3 text-right font-mono text-white/50">
                    {formatIDR(li.rate_snapshot)}
                  </td>
                  <td className="px-5 py-3 text-right font-mono text-white">
                    {formatIDR(li.subtotal_idr)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>

        {estimate.applied_multipliers.length > 0 && (
          <div className="card p-5 mb-5">
            <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest mb-3">
              Multipliers
            </h2>
            {estimate.applied_multipliers.map((m) => (
              <div
                key={m.id}
                className="flex justify-between text-sm py-1.5 border-b border-sqe-border last:border-0"
              >
                <span className="text-white/50">Multiplier #{m.multiplier_id}</span>
                <span
                  className={`font-mono font-medium ${
                    m.factor_snapshot >= 0 ? "text-yellow-400" : "text-green-400"
                  }`}
                >
                  {m.factor_snapshot >= 0 ? "+" : ""}
                  {(m.factor_snapshot * 100).toFixed(0)}%
                </span>
              </div>
            ))}
          </div>
        )}

        <div className="card p-5 mb-8">
          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-white/40">
              <span>Subtotal</span>
              <span className="font-mono">{formatIDR(estimate.subtotal_idr)}</span>
            </div>
            <div className="flex justify-between text-white font-bold text-lg pt-2 border-t border-sqe-border">
              <span>Total</span>
              <span className="font-mono gradient-text">{formatIDR(estimate.total_idr)}</span>
            </div>
          </div>
        </div>

        {estimate.status === "draft" && (
          <EstimateActions estimateId={estimate.id} approvers={approvers} />
        )}
      </div>
    </div>
  );
}
