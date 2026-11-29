import Link from "next/link";
import Footer from "@/components/Footer";
import Navbar from "@/components/Navbar";
import { estimatesApi } from "@/lib/api";
import { formatIDR, formatDate, type EstimateStatus } from "@/lib/types";
import { requireUser } from "@/lib/auth";

const STATUS_STYLE: Record<EstimateStatus, string> = {
  draft: "bg-white/5 text-white/40 border border-white/10",
  submitted: "bg-yellow-500/10 text-yellow-300 border border-yellow-500/20",
  approved: "bg-green-500/10 text-green-400 border border-green-500/20",
  rejected: "bg-red-500/10 text-red-400 border border-red-500/20",
};

export default async function DashboardPage() {
  const user = await requireUser(["pm"]);
  const estimates = await estimatesApi.list();

  return (
    <div className="flex min-h-screen flex-col bg-sqe-navy">
      <Navbar user={user} />
      <div className="flex-1 max-w-6xl w-full mx-auto px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <div className="flex flex-col gap-4 mb-8 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white">My Estimates</h1>
            <p className="text-sm text-white/40 mt-1">
              Track and manage your project cost estimates
            </p>
          </div>
          <Link href="/estimates/new" className="btn-primary text-center sm:text-left sm:self-start">
            + New Estimate
          </Link>
        </div>

        {estimates.length === 0 ? (
          <div className="card p-16 text-center">
            <p className="text-white/30 text-sm">No estimates yet.</p>
            <Link
              href="/estimates/new"
              className="mt-4 inline-block text-sm text-sqe-blue hover:underline"
            >
              Create your first estimate →
            </Link>
          </div>
        ) : (
          <div className="card overflow-x-auto">
            <table className="w-full text-sm min-w-[640px]">
              <thead>
                <tr className="border-b border-sqe-border text-white/30 text-xs uppercase tracking-wide">
                  <th className="px-5 py-3 text-left font-medium">Project</th>
                  <th className="px-5 py-3 text-left font-medium">Client</th>
                  <th className="px-5 py-3 text-left font-medium">Status</th>
                  <th className="px-5 py-3 text-left font-medium">Approver</th>
                  <th className="px-5 py-3 text-right font-medium">Total</th>
                  <th className="px-5 py-3 text-left font-medium">Created</th>
                </tr>
              </thead>
              <tbody>
                {estimates.map((e, i) => (
                  <tr
                    key={e.id}
                    className={`hover:bg-white/3 transition-colors ${
                      i < estimates.length - 1 ? "border-b border-sqe-border" : ""
                    }`}
                  >
                    <td className="px-5 py-4">
                      <Link
                        href={`/estimates/${e.id}`}
                        className="font-medium text-white hover:text-sqe-blue transition-colors"
                      >
                        {e.project_name}
                      </Link>
                    </td>
                    <td className="px-5 py-4 text-white/50">{e.client_name}</td>
                    <td className="px-5 py-4">
                      <span
                        className={`inline-block px-2.5 py-0.5 rounded-full text-xs font-medium ${STATUS_STYLE[e.status]}`}
                      >
                        {e.status}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-white/50">{e.approver_name ?? "—"}</td>
                    <td className="px-5 py-4 text-right font-mono text-white/80">
                      {formatIDR(e.total_idr)}
                    </td>
                    <td className="px-5 py-4 text-white/30">{formatDate(e.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <Footer />
    </div>
  );
}
