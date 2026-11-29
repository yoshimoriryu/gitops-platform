"use server";

import { redirect } from "next/navigation";
import { estimatesApi } from "@/lib/api";
import type { CreateEstimatePayload } from "@/lib/types";
import { logActionError } from "@/lib/log";

export async function createEstimateAction(
  payload: CreateEstimatePayload
): Promise<{ id?: number; error?: string }> {
  try {
    const est = await estimatesApi.create(payload);
    return { id: est.id };
  } catch (e) {
    logActionError("createEstimate", e);
    return { error: e instanceof Error ? e.message : "Failed to create estimate" };
  }
}

export async function redirectToEstimate(id: number) {
  redirect(`/estimates/${id}`);
}
