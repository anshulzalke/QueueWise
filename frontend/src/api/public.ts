import { apiClient } from "./client";
import type { PublicBusinessInfo, PublicDisplayData, PublicToken } from "../types";

export async function fetchPublicBusiness(slug: string): Promise<PublicBusinessInfo> {
  const { data } = await apiClient.get<PublicBusinessInfo>(`/public/businesses/${slug}`);
  return data;
}

export async function joinPublicQueue(
  slug: string,
  payload: {
    service_id: number;
    customer_name: string;
    customer_phone?: string;
    customer_meta?: Record<string, string>;
  }
): Promise<PublicToken> {
  const { data } = await apiClient.post<PublicToken>(
    `/public/businesses/${slug}/join`,
    payload
  );
  return data;
}

export async function fetchTrackedToken(publicTrackingId: string): Promise<PublicToken> {
  const { data } = await apiClient.get<PublicToken>(`/public/track/${publicTrackingId}`);
  return data;
}

export async function sendCustomerAction(
  publicTrackingId: string,
  action: "on_the_way" | "arrived" | "cancel",
  expectedVersion?: number
): Promise<PublicToken> {
  const { data } = await apiClient.post<PublicToken>(
    `/public/track/${publicTrackingId}/action`,
    {
      action,
      expected_version: expectedVersion,
    }
  );
  return data;
}

export async function rejoinPublicQueue(publicTrackingId: string): Promise<PublicToken> {
  const { data } = await apiClient.post<PublicToken>(
    `/public/track/${publicTrackingId}/rejoin`
  );
  return data;
}

export async function fetchPublicDisplay(slug: string): Promise<PublicDisplayData> {
  const { data } = await apiClient.get<PublicDisplayData>(
    `/public/businesses/${slug}/display`
  );
  return data;
}
