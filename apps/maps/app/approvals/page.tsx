import Link from "next/link";
import Navbar from "@/components/Navbar";
import { approvalsApi } from "@/lib/api";
import { formatDate, type ApprovalStatus } from "@/lib/types";
import { requireUser } from "@/lib/auth";

const STATUS_STYLE: Record<ApprovalStatus, string> = {
  pending: "bg-yellow-500/10 text-yellow-300 border border-yellow-500/20",
  approved: "bg-green-500/10 text-green-400 border border-green-500/20",
  rejected: "bg-red-500/10 text-red-400 border border-red-500/20",
};

// Inbox ordering: pending estimates surface first so the approver sees
// what needs action; approved/rejected stay visible for reference.
const STATUS_ORDER: Record<ApprovalStatus, number> = {
  pending: 0,
  approved: 1,
  rejected: 2,
};

export default async function ApprovalsPage() {
  const user = await requireUser(["approver"]);
  const raw = await approvalsApi.list();
  const approvals = [...raw].sort((a, b) => {
    const s = STATUS_ORDER[a.status] - STATUS_ORDER[b.status];
    if (s !== 0) return s;
    return b.created_at.localeCompare(a.created_at);
  });

  return (
    <div className="min-h-screen bg-sqe-navy">
      <Navbar user={user} />
      <div className="max-w-6xl mx-auto px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-white">Approval Inbox</h1>
          <p className="text-sm text-white/40 mt-1">
            Review and decide on submitted estimates
          </p>
        </div>

        {approvals.length === 0 ? (
          <div className="card p-16 text-center">
            <p className="text-white/30 text-sm">Your inbox is empty.</p>
          </div>
        ) : (
          <div className="card overflow-x-auto">
            <table className="w-full text-sm min-w-[600px]">
              <thead>
                <tr className="border-b border-sqe-border text-white/30 text-xs uppercase tracking-wide">
                  <th className="px-5 py-3 text-left font-medium">Estimate</th>
                  <th className="px-5 py-3 text-left font-medium">Status</th>
                  <th className="px-5 py-3 text-left font-medium">Received</th>
                  <th className="px-5 py-3 text-left font-medium">Decided</th>
                  <th className="px-5 py-3" />
                </tr>
              </thead>
              <tbody>
                {approvals.map((a, i) => (
                  <tr
                    key={a.id}
                    className={`hover:bg-white/3 transition-colors ${
                      i < approvals.length - 1 ? "border-b border-sqe-border" : ""
                    }`}
                  >
                    <td className="px-5 py-4 font-medium text-white">Estimate #{a.estimate_id}</td>
                    <td className="px-5 py-4">
                      <span
                        className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium ${STATUS_STYLE[a.status]}`}
                      >
                        {a.status}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-white/40">{formatDate(a.created_at)}</td>
                    <td className="px-5 py-4 text-white/40">
                      {a.decided_at ? formatDate(a.decided_at) : "—"}
                    </td>
                    <td className="px-5 py-4 text-right">
                      <Link
                        href={`/approvals/${a.id}`}
                        className="text-xs text-sqe-blue hover:underline"
                      >
                        Review →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
