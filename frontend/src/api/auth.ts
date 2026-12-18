import { apiClient } from "./client";
import type { AuthTokenResponse, BusinessSummary, User, UserRole } from "../types";

export async function registerBusiness(payload: {
  business_name: string;
  business_slug?: string;
  owner_name: string;
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  const { data } = await apiClient.post<AuthTokenResponse>("/auth/register", payload);
  return data;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  const { data } = await apiClient.post<AuthTokenResponse>("/auth/login", payload);
  return data;
}

export async function fetchMe(): Promise<{ user: User; business: BusinessSummary }> {
  const { data } = await apiClient.get<{ user: User; business: BusinessSummary }>("/auth/me");
  return data;
}

export async function listStaff(): Promise<User[]> {
  const { data } = await apiClient.get<User[]>("/auth/staff");
  return data;
}

export async function createStaff(payload: {
  name: string;
  email: string;
  password: string;
  role: UserRole;
}): Promise<User> {
  const { data } = await apiClient.post<User>("/auth/staff", payload);
  return data;
}

export async function updateStaff(
  staffId: number,
  payload: { name?: string; role?: UserRole; is_active?: boolean }
): Promise<User> {
  const { data } = await apiClient.patch<User>(`/auth/staff/${staffId}`, payload);
  return data;
}
