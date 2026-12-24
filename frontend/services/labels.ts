export const TTL_OPTIONS = [1, 2, 6, 12, 18] as const;

export const ttlLabel = (hours: number) => (hours === 1 ? "1 hora" : `${hours} horas`);

export const CODE_STATUS: Record<string, string> = {
  active: "Activo",
  consumed: "Utilizado",
  expired: "Vencido",
  invalidated: "Invalidado",
  locked: "Bloqueado",
};

export const EVENT_STATUS: Record<string, string> = {
  success: "Correcto",
  rejected: "Rechazado",
  info: "Informativo",
};

export const EVENT_TYPES: Record<string, string> = {
  user_registered: "Cuenta creada",
  login: "Inicio de sesión",
  logout: "Cierre de sesión",
  session_revoked: "Sesión revocada",
  password_changed: "Cambio de contraseña",
  mfa_enabled: "Activación de dos pasos",
  mfa_disabled: "Desactivación de dos pasos",
  role_changed: "Cambio de rol",
  user_status_changed: "Cambio de estado de cuenta",
  settings_updated: "Ajustes modificados",
  card_created: "Tarjeta creada",
  card_updated: "Tarjeta modificada",
  card_deleted: "Tarjeta eliminada",
  code_generated: "Código generado",
  code_validated: "Validación de código",
  code_expired: "Código vencido",
  code_invalidated: "Código invalidado",
  code_locked: "Código bloqueado",
  visa_generate: "Visa: generar",
  visa_enroll: "Visa: inscribir",
  visa_unenroll: "Visa: dar de baja",
  visa_inquiry: "Visa: consultar",
};

const DETAILS: Record<string, string> = {
  valid: "Código válido",
  incorrect_code: "Código incorrecto",
  expired_code: "Código vencido",
  already_used: "Código ya utilizado",
  invalidated_code: "Código invalidado",
  code_locked: "Código bloqueado",
  card_disabled: "Tarjeta desactivada",
  card_expired: "Tarjeta vencida",
  no_code: "Sin código generado",
  superseded: "Reemplazado por otro",
  manual: "Acción manual",
  bad_credentials: "Credenciales incorrectas",
  bad_totp: "Código TOTP incorrecto",
  user_disabled: "Cuenta desactivada",
  refresh_reuse: "Token de refresco reutilizado",
  alias: "Alias",
  status_active: "Activada",
  status_disabled: "Desactivada",
};

export function detailLabel(detail: string | null): string {
  if (!detail) return "";
  const ttl = detail.match(/^ttl_(\d+)h$/);
  if (ttl) return `Vigencia de ${ttlLabel(Number(ttl[1]))}`;
  return detail
    .split(",")
    .map((part) => DETAILS[part] ?? part)
    .join(", ");
}

export const ENVIRONMENTS: Record<string, string> = {
  simulation: "Simulación local",
  visa_mock: "Visa (ficticio)",
  visa_sandbox: "Visa Sandbox",
};

const dateTime = new Intl.DateTimeFormat("es", { dateStyle: "medium", timeStyle: "medium" });

export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));
export const formatExpiry = (isoDate: string) => isoDate.replace(/^(\d+)-(\d+)-.*/, "$2/$1");

export function formatRemaining(ms: number): string {
  const total = Math.max(0, Math.ceil(ms / 1000));
  return [Math.floor(total / 3600), Math.floor(total / 60) % 60, total % 60]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
}

/** "2029-05" pasa a ser el último día de ese mes, como en una tarjeta. */
export function endOfMonth(month: string): string {
  const [year, number] = month.split("-").map(Number);
  return new Date(Date.UTC(year, number, 0)).toISOString().slice(0, 10);
}
