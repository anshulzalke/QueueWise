import { apiClient } from "./client";
import type { Business, Counter, FormConfig, Service } from "../types";

export async function fetchBusiness(): Promise<Business> {
  const { data } = await apiClient.get<Business>("/business");
  return data;
}

export async function updateBusinessSettings(payload: {
  name?: string;
  grace_period_minutes?: number;
  alert_intervals_json?: number[];
  working_hours_json?: Record<string, string>;
  form_config?: FormConfig;
  max_rejoin_attempts?: number;
  is_paused?: boolean;
  is_open?: boolean;
}): Promise<Business> {
  const { data } = await apiClient.patch<Business>("/business", payload);
  return data;
}

export async function updateQueueStatus(payload: {
  is_paused?: boolean;
  is_open?: boolean;
}): Promise<Business> {
  const { data } = await apiClient.patch<Business>("/business/queue-status", payload);
  return data;
}

export async function listServices(): Promise<Service[]> {
  const { data } = await apiClient.get<Service[]>("/services");
  return data;
}

export async function createService(payload: {
  name: string;
  code_prefix: string;
  avg_service_minutes: number;
  is_active: boolean;
}): Promise<Service> {
  const { data } = await apiClient.post<Service>("/services", payload);
  return data;
}

export async function updateService(
  serviceId: number,
  payload: Partial<{
    name: string;
    code_prefix: string;
    avg_service_minutes: number;
    is_active: boolean;
  }>
): Promise<Service> {
  const { data } = await apiClient.patch<Service>(`/services/${serviceId}`, payload);
  return data;
}

export async function deleteService(serviceId: number): Promise<void> {
  await apiClient.delete(`/services/${serviceId}`);
}

export async function listCounters(): Promise<Counter[]> {
  const { data } = await apiClient.get<Counter[]>("/counters");
  return data;
}

export async function createCounter(payload: {
  name: string;
  service_id: number | null;
  assigned_staff_id: number | null;
  is_active: boolean;
}): Promise<Counter> {
  const { data } = await apiClient.post<Counter>("/counters", payload);
  return data;
}

export async function updateCounter(
  counterId: number,
  payload: Partial<{
    name: string;
    service_id: number | null;
    assigned_staff_id: number | null;
    is_active: boolean;
  }>
): Promise<Counter> {
  const { data } = await apiClient.patch<Counter>(`/counters/${counterId}`, payload);
  return data;
}

export async function toggleCounter(counterId: number): Promise<Counter> {
  const { data } = await apiClient.post<Counter>(`/counters/${counterId}/toggle`);
  return data;
}

export async function deleteCounter(counterId: number): Promise<void> {
  await apiClient.delete(`/counters/${counterId}`);
}

export async function fetchBusinessQrBlob(fmt: "png" | "svg"): Promise<Blob> {
  const { data } = await apiClient.get<Blob>(`/business/qr`, {
    params: { fmt },
    responseType: "blob",
  });
  return data;
}
