import { apiClient } from "./client";
import type { AnalyticsSummary } from "../types";

export async function fetchAnalyticsSummary(days = 7): Promise<AnalyticsSummary> {
  const { data } = await apiClient.get<AnalyticsSummary>("/analytics/summary", {
    params: { days },
  });
  return data;
}
