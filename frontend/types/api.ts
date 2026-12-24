export type CardStatus = "active" | "disabled";
export type CodeStatus = "active" | "consumed" | "expired" | "invalidated" | "locked";
export type EventStatus = "success" | "rejected" | "info";

export interface User {
  id: string;
  username: string;
  email: string;
  role: "user" | "admin";
  status: CardStatus;
  created_at: string;
  mfa_enabled: boolean;
}

export interface Card {
  id: string;
  alias: string;
  network: string;
  test_identifier: string;
  expiration_date: string;
  status: CardStatus;
  created_at: string;
}

export interface CodeRecord {
  id: string;
  card_id: string;
  status: CodeStatus;
  created_at: string;
  expires_at: string;
  consumed_at: string | null;
}

export interface GeneratedCode extends CodeRecord {
  code: string;
}

export interface ValidationResponse {
  accepted: boolean;
  result: string;
  message: string;
}

export interface SecurityEvent {
  id: string;
  card_alias: string | null;
  event_type: string;
  event_status: EventStatus;
  detail: string | null;
  request_id: string;
  environment: string;
  created_at: string;
  username?: string | null;
}

export interface EventPage {
  items: SecurityEvent[];
  total: number;
  page: number;
  page_size: number;
}

export interface UsageStats {
  total_cards: number;
  codes_generated: number;
  codes_active: number;
  codes_accepted: number;
  codes_expired: number;
  validations_rejected: number;
}

export interface Provider {
  name: string;
  label: string;
  status: "active" | "mock" | "ready" | "misconfigured" | "disabled" | "reserved";
  detail: string;
}

export interface Environment {
  operating_mode: "simulation" | "visa_sandbox";
  banner: string;
  providers: Provider[];
}

export interface Dashboard {
  stats: UsageStats;
  recent_events: SecurityEvent[];
  environment: Environment;
}

export interface AdminOverview {
  users_total: number;
  users_active: number;
  users_with_mfa: number;
  stats: UsageStats;
}

export interface SimulationSettings {
  default_ttl_hours: number;
  max_failed_attempts: number;
  registration_enabled: boolean;
}

export interface VisaStatus {
  provider: "disabled" | "visa_mock" | "visa_sandbox";
  status: string;
  environment: string;
  missing_configuration: string[];
  capabilities: { operation: string; supported: boolean; detail: string }[];
}

export interface VisaResult {
  provider: string;
  operation: string;
  visa_authorized: boolean;
  transaction_id: string | null;
  action_code: string | null;
  items_returned: number | null;
  enrolled: boolean | null;
  notice: string;
}
