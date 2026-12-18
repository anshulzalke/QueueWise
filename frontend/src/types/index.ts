export type UserRole = "OWNER" | "STAFF";

export type TokenStatus =
  | "WAITING"
  | "ON_THE_WAY"
  | "ARRIVED"
  | "CALLED"
  | "GRACE_PERIOD"
  | "SERVING"
  | "COMPLETED"
  | "NO_SHOW"
  | "CANCELLED";

export interface User {
  id: number;
  business_id: number;
  name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface BusinessSummary {
  id: number;
  name: string;
  slug: string;
  is_paused: boolean;
  is_open: boolean;
}

export interface ExtraFieldConfig {
  key: string;
  label: string;
  type: "text" | "number" | "tel" | "email";
  required: boolean;
}

export interface FormConfig {
  service_label: string;
  show_phone: boolean;
  require_phone: boolean;
  extra_fields: ExtraFieldConfig[];
}

export interface Business extends BusinessSummary {
  grace_period_minutes: number;
  alert_intervals_json: number[];
  working_hours_json: Record<string, string>;
  form_config: FormConfig;
  max_rejoin_attempts: number;
  created_at: string;
  updated_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
  business: BusinessSummary;
}

export interface Service {
  id: number;
  business_id: number;
  name: string;
  code_prefix: string;
  avg_service_minutes: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Counter {
  id: number;
  business_id: number;
  name: string;
  service_id: number | null;
  assigned_staff_id: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface PublicServiceSummary {
  id: number;
  name: string;
  code_prefix: string;
  avg_service_minutes: number;
  waiting_count: number;
  estimated_wait_minutes: number;
}

export interface PublicBusinessInfo {
  name: string;
  slug: string;
  is_open: boolean;
  is_paused: boolean;
  grace_period_minutes: number;
  max_rejoin_attempts: number;
  working_hours_json: Record<string, string>;
  form_config: FormConfig;
  services: PublicServiceSummary[];
}

export interface QueueEventPublic {
  from_status: TokenStatus | null;
  to_status: TokenStatus;
  note: string | null;
  created_at: string;
}

export interface PublicToken {
  public_tracking_id: string;
  token_number: string;
  status: TokenStatus;
  business_name: string;
  business_slug: string;
  is_paused: boolean;
  is_open: boolean;
  service_name: string;
  counter_name: string | null;
  customer_first_name: string;
  queue_ahead_count: number;
  estimated_wait_minutes: number;
  eta_window_min: number;
  eta_window_max: number;
  last_updated_at: string;
  called_at: string | null;
  grace_expires_at: string | null;
  rejoin_count: number;
  max_rejoin_attempts: number;
  can_rejoin: boolean;
  version: number;
  created_at: string;
  events: QueueEventPublic[];
}

export interface StaffToken {
  id: number;
  business_id: number;
  service_id: number;
  service_name: string;
  service_prefix: string;
  counter_id: number | null;
  counter_name: string | null;
  token_number: string;
  public_tracking_id: string;
  customer_name: string;
  customer_phone: string | null;
  customer_meta: Record<string, string>;
  status: TokenStatus;
  priority_level: number;
  rejoin_count: number;
  is_walk_in: boolean;
  called_at: string | null;
  grace_expires_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  version: number;
  created_at: string;
  updated_at: string;
  queue_ahead_count: number;
  estimated_wait_minutes: number;
}

export interface DisplayNowServingItem {
  token_number: string;
  service_name: string;
  counter_name: string | null;
  status: TokenStatus;
}

export interface DisplayUpNextItem {
  token_number: string;
  service_name: string;
  status: TokenStatus;
}

export interface DisplayCompletedItem {
  token_number: string;
  service_name: string;
  counter_name: string | null;
  completed_at: string | null;
}

export interface PublicDisplayData {
  business_name: string;
  business_slug: string;
  is_open: boolean;
  is_paused: boolean;
  updated_at: string;
  now_serving: DisplayNowServingItem[];
  up_next: DisplayUpNextItem[];
  recently_completed: DisplayCompletedItem[];
}

export interface DailyVolumePoint {
  date: string;
  total: number;
  completed: number;
  no_show: number;
  cancelled: number;
}

export interface PeakHourPoint {
  hour_label: string;
  count: number;
}

export interface ServiceBreakdownPoint {
  service_name: string;
  code_prefix: string;
  total: number;
  completed: number;
  no_show: number;
}

export interface AnalyticsSummary {
  days: number;
  total_tokens: number;
  completed_tokens: number;
  no_show_tokens: number;
  cancelled_tokens: number;
  active_tokens: number;
  no_show_rate_percent: number;
  avg_wait_minutes: number;
  avg_service_minutes: number;
  daily_volume: DailyVolumePoint[];
  peak_hours: PeakHourPoint[];
  by_service: ServiceBreakdownPoint[];
}
