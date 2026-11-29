"use server";

import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
import { estimatesApi } from "@/lib/api";
import { logActionError } from "@/lib/log";

export async function deleteEstimateAction(id: number): Promise<{ error?: string }> {
  try {
    await estimatesApi.delete(id);
  } catch (e) {
    logActionError("deleteEstimate", e);
    return { error: e instanceof Error ? e.message : "Failed to delete" };
  }
  revalidatePath("/dashboard");
  redirect("/dashboard");
}

export async function submitEstimateAction(
  id: number,
  approverId: number
): Promise<{ error?: string }> {
  try {
    await estimatesApi.submit(id, approverId);
  } catch (e) {
    logActionError("submitEstimate", e);
    return { error: e instanceof Error ? e.message : "Failed to submit" };
  }
  revalidatePath("/dashboard");
  redirect("/dashboard");
}
