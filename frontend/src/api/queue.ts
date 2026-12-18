import { apiClient } from "./client";
import type { StaffToken, TokenStatus } from "../types";

export async function listQueueTokens(params?: {
  service_id?: number;
  active_only?: boolean;
}): Promise<StaffToken[]> {
  const { data } = await apiClient.get<StaffToken[]>("/queue/tokens", { params });
  return data;
}

export async function issueWalkInToken(payload: {
  service_id: number;
  customer_name: string;
  customer_phone?: string;
  customer_meta?: Record<string, string>;
  priority_level?: number;
  mark_arrived?: boolean;
}): Promise<StaffToken> {
  const { data } = await apiClient.post<StaffToken>("/queue/walk-in", payload);
  return data;
}

export async function callNextToken(counterId: number): Promise<StaffToken> {
  const { data } = await apiClient.post<StaffToken>("/queue/call-next", {
    counter_id: counterId,
  });
  return data;
}

export async function transitionStaffToken(
  tokenId: number,
  payload: {
    to_status: TokenStatus;
    counter_id?: number | null;
    note?: string;
    expected_version?: number;
  }
): Promise<StaffToken> {
  const { data } = await apiClient.post<StaffToken>(
    `/queue/tokens/${tokenId}/transition`,
    payload
  );
  return data;
}
