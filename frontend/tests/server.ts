import { vi } from "vitest";

type Reply = unknown | ((body: unknown) => unknown);

export class Fail {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly message = "Mensaje del servidor.",
  ) {}
}

/** Sustituye fetch por respuestas fijas: { "GET /cards": [...] }. */
export function mockApi(routes: Record<string, Reply>) {
  const calls: { key: string; body: unknown; headers: Record<string, string> }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      const key = `${init.method} ${url.replace(/^\/api/, "").split("?")[0]}`;
      const body = init.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ key, body, headers: init.headers as Record<string, string> });
      if (!(key in routes)) throw new Error(`Ruta sin simular: ${key}`);
      const route = routes[key];
      const value = typeof route === "function" ? route(body) : route;
      if (value instanceof Fail) {
        const error = { code: value.code, message: value.message, request_id: "req-1" };
        return new Response(JSON.stringify({ error }), { status: value.status });
      }
      return value === undefined
        ? new Response(null, { status: 204 })
        : new Response(JSON.stringify(value), { status: 200 });
    }),
  );
  return calls;
}

export const card = {
  id: "card-1",
  alias: "Pruebas",
  network: "VISA_SIM",
  test_identifier: "SIM-VISA-AB12-CD34-EF56",
  expiration_date: "2030-05-31",
  status: "active",
  created_at: "2026-12-01T10:00:00Z",
};

export const settings = { default_ttl_hours: 1, max_failed_attempts: 5, registration_enabled: true };

export const event = {
  id: "11111111-aaaa",
  card_alias: "Pruebas",
  event_type: "code_validated",
  event_status: "rejected",
  detail: "incorrect_code",
  request_id: "22222222-bbbb",
  environment: "simulation",
  created_at: "2026-12-01T10:00:00Z",
};

export const user = {
  id: "u1",
  username: "ana",
  email: "ana@example.com",
  role: "user",
  status: "active",
  created_at: "2026-12-01T10:00:00Z",
  mfa_enabled: false,
};
