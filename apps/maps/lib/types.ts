export type Role = "admin" | "pm" | "approver";
export type EstimateStatus = "draft" | "submitted" | "approved" | "rejected";
export type ApprovalStatus = "pending" | "approved" | "rejected";

export interface User {
  id: number;
  email: string;
  name: string | null;
  role: Role;
  created_at: string;
  is_bootstrap_admin?: boolean;
}
export interface RateCatalog {
  id: number;
  role_name: string;
  seniority: string;
  rate_idr: number;
  updated_at: string;
}
export interface Multiplier {
  id: number;
  name: string;
  factor: number;
  description: string | null;
  updated_at: string;
}
export interface LineItem {
  id: number;
  role_name: string;
  seniority: string;
  hours: number;
  rate_snapshot: number;
  subtotal_idr: number;
}
export interface AppliedMultiplier {
  id: number;
  multiplier_id: number;
  factor_snapshot: number;
}
export interface Estimate {
  id: number;
  creator_id: number;
  project_name: string;
  client_name: string;
  status: EstimateStatus;
  subtotal_idr: number;
  total_idr: number;
  created_at: string;
  updated_at: string;
  line_items: LineItem[];
  applied_multipliers: AppliedMultiplier[];
  approver_name: string | null;
  // Snapshot of the approver's decision so the PM can see the rejection
  // reason (or approve comment) without needing the approval row.
  approval_status: ApprovalStatus | null;
  approval_comment: string | null;
  approval_decided_at: string | null;
}
export interface Approval {
  id: number;
  estimate_id: number;
  approver_id: number;
  status: ApprovalStatus;
  comment: string | null;
  decided_at: string | null;
  created_at: string;
}
export interface AuditLog {
  id: number;
  estimate_id: number;
  actor_id: number;
  from_status: string | null;
  to_status: string;
  comment: string | null;
  created_at: string;
}

export interface CreateEstimatePayload {
  project_name: string;
  client_name: string;
  line_items: { role_name: string; seniority: string; hours: number }[];
  multiplier_ids: number[];
}

export const COOKIE_NAME = "dora_jwt";

export const formatIDR = (n: number) =>
  new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    minimumFractionDigits: 0,
  }).format(n);

export const formatDate = (s: string) =>
  new Date(s).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
