"use server";

import { revalidatePath } from "next/cache";
import { approvalsApi } from "@/lib/api";
import { logActionError } from "@/lib/log";

export async function decideAction(
  approvalId: number,
  decision: "approved" | "rejected",
  comment: string
): Promise<{ error?: string }> {
  if (decision === "rejected" && !comment.trim()) {
    return { error: "A comment is required when rejecting." };
  }
  try {
    await approvalsApi.decide(approvalId, decision, comment || undefined);
  } catch (e) {
    logActionError("decideApproval", e);
    return { error: e instanceof Error ? e.message : "Failed to submit decision" };
  }
  revalidatePath(`/approvals/${approvalId}`);
  revalidatePath("/approvals");
  return {};
}
