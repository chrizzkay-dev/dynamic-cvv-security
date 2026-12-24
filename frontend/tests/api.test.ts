import { afterEach, expect, test, vi } from "vitest";

import { api, ApiError, SESSION_LOST } from "@/services/api";
import { detailLabel, endOfMonth, formatExpiry, formatRemaining } from "@/services/labels";

import { Fail, mockApi } from "./server";

afterEach(() => {
  document.cookie = "dcvv_csrf=; max-age=0";
});

test("envía el token CSRF solo en operaciones que modifican", async () => {
  document.cookie = "dcvv_csrf=abc123";
  const calls = mockApi({ "GET /x": 1, "POST /x": 1 });
  await api("GET", "/x");
  await api("POST", "/x", {});
  expect(calls[0].headers["X-CSRF-Token"]).toBeUndefined();
  expect(calls[1].headers["X-CSRF-Token"]).toBe("abc123");
});

test("renueva la sesión una sola vez para peticiones simultáneas", async () => {
  let fresh = false;
  const calls = mockApi({
    "GET /x": () => (fresh ? "ok" : new Fail(401, "not_authenticated")),
    "POST /auth/refresh": () => {
      fresh = true;
    },
  });
  expect(await Promise.all([api("GET", "/x"), api("GET", "/x")])).toEqual(["ok", "ok"]);
  expect(calls.filter((c) => c.key === "POST /auth/refresh")).toHaveLength(1);
});

test("avisa cuando la sesión no puede renovarse", async () => {
  mockApi({
    "GET /x": new Fail(401, "not_authenticated"),
    "POST /auth/refresh": new Fail(401, "session_expired"),
  });
  const lost = vi.fn();
  window.addEventListener(SESSION_LOST, lost, { once: true });
  await expect(api("GET", "/x")).rejects.toBeInstanceOf(ApiError);
  expect(lost).toHaveBeenCalledOnce();
});

test("credenciales incorrectas no intentan renovar", async () => {
  const calls = mockApi({ "POST /auth/login": new Fail(401, "invalid_credentials") });
  await expect(api("POST", "/auth/login", {})).rejects.toMatchObject({
    code: "invalid_credentials",
  });
  expect(calls).toHaveLength(1);
});

test("respuestas no JSON y fallos de red dan mensajes claros", async () => {
  vi.stubGlobal("fetch", async () => new Response("Internal Server Error", { status: 500 }));
  await expect(api("GET", "/x")).rejects.toMatchObject({ code: "backend_unavailable" });
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("failed");
  });
  await expect(api("GET", "/x")).rejects.toMatchObject({ code: "network" });
});

test("formatos", () => {
  expect(formatRemaining(18 * 3_600_000)).toBe("18:00:00");
  expect(formatRemaining(61_000)).toBe("00:01:01");
  expect(formatRemaining(-5)).toBe("00:00:00");
  expect(endOfMonth("2029-12")).toBe("2029-12-31");
  expect(formatExpiry("2029-05-31")).toBe("05/2029");
  expect(detailLabel("ttl_1h")).toBe("Vigencia de 1 hora");
  expect(detailLabel("alias,status_disabled")).toBe("Alias, Desactivada");
});
