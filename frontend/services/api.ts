/** Cliente HTTP único. Los tokens viven en cookies HttpOnly, nunca en JavaScript. */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly requestId?: string,
  ) {
    super(message);
  }
}

export const SESSION_LOST = "dcvv:session-lost";

function csrfToken(): string {
  return document.cookie.match(/(?:^|; )dcvv_csrf=([^;]*)/)?.[1] ?? "";
}

async function toError(response: Response): Promise<ApiError> {
  try {
    const { error } = await response.json();
    const details = (error.fields ?? []).map((f: { reason: string }) => f.reason);
    const message = [error.message, ...new Set(details)].join(" ");
    return new ApiError(response.status, error.code, message, error.request_id);
  } catch {
    return new ApiError(
      response.status,
      "backend_unavailable",
      "El servidor no responde. Compruebe que el backend está en marcha.",
    );
  }
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  try {
    return await fetch(`/api${path}`, {
      method,
      headers: {
        ...(body !== undefined && { "Content-Type": "application/json" }),
        ...(method !== "GET" && { "X-CSRF-Token": csrfToken() }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, "network", "No hay conexión con el servidor. Inténtelo de nuevo.");
  }
}

let refreshing: Promise<boolean> | null = null;

/** Una renovación a la vez, también entre pestañas: el token de refresco es de un solo uso. */
function refreshSession(): Promise<boolean> {
  const run = async () => (await send("POST", "/auth/refresh")).ok;
  refreshing ??= (
    navigator.locks ? navigator.locks.request("dcvv-refresh", run) : run()
  ).finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response = await send(method, path, body);
  if (response.status === 401) {
    const error = await toError(response);
    if (error.code !== "not_authenticated") throw error;
    if (!(await refreshSession())) {
      window.dispatchEvent(new Event(SESSION_LOST));
      throw error;
    }
    response = await send(method, path, body);
  }
  if (!response.ok) throw await toError(response);
  return (response.status === 204 ? undefined : await response.json()) as T;
}
