import Link from "next/link";
import { notFound } from "next/navigation";
import Navbar from "@/components/Navbar";
import { ApiError, approvalsApi } from "@/lib/api";
import { formatDate, formatIDR } from "@/lib/types";
import { requireUser } from "@/lib/auth";
import DecisionForm from "./DecisionForm";

export default async function ApprovalDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const apId = Number(id);
  const user = await requireUser(["approver"]);

  let approval;
  try {
    approval = await approvalsApi.get(apId);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    throw e;
  }

  const [estimate, auditLog] = await Promise.all([
    approvalsApi.getEstimate(apId).catch(() => null),
    approvalsApi.auditLog(apId).catch(() => []),
  ]);

  return (
    <div className="min-h-screen bg-sqe-navy">
      <Navbar user={user} />
      <div className="max-w-4xl mx-auto px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <Link
          href="/approvals"
          className="text-white/30 hover:text-white text-sm transition-colors mb-6 inline-block"
        >
          ← Inbox
        </Link>

        <div className="mb-8">
          {estimate ? (
            <>
              <h1 className="text-2xl font-bold text-white">{estimate.project_name}</h1>
              <p className="text-white/40 text-sm mt-1">{estimate.client_name}</p>
            </>
          ) : (
            <h1 className="text-2xl font-bold text-white">Estimate #{approval.estimate_id}</h1>
          )}
        </div>

        {estimate && (
          <>
            <div className="card mb-5">
              <div className="px-5 py-3 border-b border-sqe-border">
                <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest">
                  Line Items
                </h2>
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

            <div className="card p-5 mb-5">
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
          </>
        )}

        {approval.status === "pending" ? (
          <DecisionForm approvalId={approval.id} />
        ) : (
          <div
            className={`card p-4 mb-6 text-sm ${
              approval.status === "approved"
                ? "border-green-500/20 bg-green-500/5"
                : "border-red-500/20 bg-red-500/5"
            }`}
          >
            <span
              className={`font-semibold capitalize ${
                approval.status === "approved" ? "text-green-400" : "text-red-400"
              }`}
            >
              {approval.status}
            </span>
            {approval.comment && <span className="text-white/50 ml-2">— {approval.comment}</span>}
            {approval.decided_at && (
              <span className="text-white/30 ml-2 text-xs">on {formatDate(approval.decided_at)}</span>
            )}
          </div>
        )}

        {auditLog.length > 0 && (
          <div className="mt-6">
            <h2 className="text-xs font-semibold text-white/30 uppercase tracking-widest mb-3">
              Audit Log
            </h2>
            <div className="card divide-y divide-sqe-border">
              {auditLog.map((log) => (
                <div key={log.id} className="flex items-start gap-4 px-5 py-3 text-sm">
                  <span className="text-white/25 text-xs mt-0.5 shrink-0 w-24">
                    {formatDate(log.created_at)}
                  </span>
                  <span className="text-white/50">
                    {log.from_status && (
                      <>
                        <span className="text-white/30">{log.from_status}</span>
                        <span className="text-white/20 mx-1.5">→</span>
                      </>
                    )}
                    <span className="text-white font-medium">{log.to_status}</span>
                    {log.comment && <span className="text-white/30 ml-2">— {log.comment}</span>}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
