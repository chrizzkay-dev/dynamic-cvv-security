import { createHmac, randomBytes } from "node:crypto";

import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "clave-larga-de-prueba";

async function register(page: Page) {
  const name = `u${randomBytes(4).toString("hex")}`;
  await page.goto("/register");
  await page.getByLabel("Usuario").fill(name);
  await page.getByLabel("Correo").fill(`${name}@example.com`);
  await page.getByLabel("Contraseña").fill(PASSWORD);
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  return name;
}

async function login(page: Page, name: string) {
  await page.goto("/login");
  await page.getByLabel("Usuario o correo").fill(name);
  await page.getByLabel("Contraseña").fill(PASSWORD);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
}

async function createCard(page: Page, alias: string) {
  await page.goto("/cards");
  await page.getByRole("button", { name: "Crear tarjeta" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Alias").fill(alias);
  await dialog.getByRole("button", { name: "Crear tarjeta" }).click();
  await expect(page.getByRole("heading", { name: alias })).toBeVisible();
}

test("recorrido completo: tarjeta, código, validación, reutilización e historial", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(e.message));
  page.on("console", (m) => {
    if (m.type() === "error" && /Content Security|hydrat/i.test(m.text())) problems.push(m.text());
  });
  await register(page);
  await createCard(page, "Compra demo");
  await page.getByRole("link", { name: "Usar" }).click();
  await page.getByLabel("Vigencia").selectOption("18");
  await page.getByRole("button", { name: "Generar código simulado" }).click();
  const code = (await page.getByTestId("simulated-code").innerText()).trim();
  expect(code).toMatch(/^\d{3}$/);
  await expect(page.getByRole("timer")).toHaveText(/^17:59:\d\d$/);
  await page.getByRole("link", { name: "Ir a validar" }).click();
  await page.getByRole("textbox", { name: "Código simulado" }).fill(code);
  await page.getByRole("button", { name: "Validar código" }).click();
  await expect(page.getByText("Código aceptado")).toBeVisible();
  await page.getByRole("button", { name: "Validar código" }).click();
  await expect(page.getByTestId("outcome")).toContainText("ya fue utilizado");

  await page.getByRole("link", { name: "Historial" }).click();
  await expect(page.getByText("Código ya utilizado")).toBeVisible();
  await page.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByTestId("codes_accepted")).toHaveText("1");
  await expect(page.getByTestId("validations_rejected")).toHaveText("1");
  await expect(page.getByRole("note")).toHaveText("SIMULACIÓN — NO UTILIZAR PARA COMPRAS REALES");
  expect(problems).toEqual([]);
});

test("los seis casos de validación dan el resultado esperado", async ({ page }) => {
  await register(page);
  await createCard(page, "Casos");
  await page.goto("/validation");
  for (const [scenario, message] of [
    ["Código válido", "Código simulado válido"],
    ["Código incorrecto", "es incorrecto"],
    ["Código vencido", "venció"],
    ["Código ya utilizado", "ya fue utilizado"],
    ["Tarjeta desactivada", "está desactivada"],
    ["Solicitud inválida", "exactamente 3 dígitos"],
  ]) {
    await page.getByRole("button", { name: `Probar: ${scenario}` }).click();
    await expect(page.getByTestId("outcome")).toContainText(message);
  }
});

test("rechaza un número de tarjeta como alias y permite eliminar", async ({ page }) => {
  await register(page);
  await page.goto("/cards");
  await page.getByRole("button", { name: "Crear tarjeta" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Alias").fill("4111 1111 1111 1111");
  await dialog.getByRole("button", { name: "Crear tarjeta" }).click();
  await expect(dialog.getByRole("alert")).toContainText("No introduzca números de tarjeta");
  await dialog.getByLabel("Alias").fill("Temporal");
  await dialog.getByRole("button", { name: "Crear tarjeta" }).click();
  await page.getByRole("button", { name: "Eliminar" }).click();
  await page.getByRole("button", { name: "Eliminar tarjeta" }).click();
  await expect(page.getByText("Todavía no tiene tarjetas ficticias")).toBeVisible();
});

test("sesión: ruta protegida, renovación, cierre y cookies", async ({ page, context }) => {
  await page.goto("/cards");
  await expect(page).toHaveURL(/\/login$/);
  await register(page);
  const cookies = Object.fromEntries((await context.cookies()).map((c) => [c.name, c]));
  expect(cookies.dcvv_access.httpOnly && cookies.dcvv_access.sameSite).toBe("Strict");
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);

  await context.clearCookies({ name: "dcvv_access" });
  await page.goto("/cards");
  await expect(page.getByRole("heading", { name: "Mis tarjetas" })).toBeVisible();

  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});

test("verificación en dos pasos", async ({ page }) => {
  const name = await register(page);
  await page.goto("/security");
  await page.getByLabel("Confirme su contraseña").fill(PASSWORD);
  await page.getByRole("button", { name: "Configurar" }).click();
  const secret = await page.getByTestId("totp-secret").innerText();
  await page.getByLabel("Código de verificación").fill(totp(secret, 0));
  await page.getByRole("button", { name: "Activar" }).click();
  await expect(page.getByText("Activa", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await login(page, name);
  await page.getByLabel("Código de verificación").fill(totp(secret, 1));
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});

test("administración: Visa ficticio etiquetado y ajustes", async ({ page }) => {
  await login(page, "admin_e2e");
  await page.getByRole("link", { name: "Administración" }).click();
  await page.getByRole("button", { name: "Probar: Generar dCVV2" }).click();
  await expect(page.getByText(/RESPUESTA FICTICIA/)).toBeVisible();
  await expect(page.getByText("No disponible")).toBeVisible();
  await expect(page.getByText("admin_e2e").first()).toBeVisible();
  await page.getByRole("link", { name: "Configuración" }).click();
  await page.getByRole("button", { name: "Guardar cambios" }).click();
  await expect(page.getByText("Cambios guardados.")).toBeVisible();
});

test("un usuario normal no accede a administración", async ({ page }) => {
  await register(page);
  await expect(page.getByRole("link", { name: "Administración" })).toHaveCount(0);
  await page.goto("/administration");
  await expect(page.getByText("requiere el rol de administrador")).toBeVisible();
});

test("móvil: menú desplegable y sin desbordamiento horizontal", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await register(page);
  await createCard(page, "Una tarjeta con un nombre bastante largo para el móvil");
  const menu = page.getByRole("navigation", { name: "Principal" });
  await expect(menu).toBeHidden();
  await page.getByRole("button", { name: "Abrir menú" }).click();
  await menu.getByRole("link", { name: "Generador CVV" }).click();
  await expect(menu).toBeHidden();
  await page.getByRole("button", { name: "Generar código simulado" }).click();
  await expect(page.getByTestId("simulated-code")).toBeVisible();
  for (const path of ["dashboard", "cards", "generator", "validation", "history", "security", "settings"]) {
    await page.goto(`/${path}`);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
});

test("cabeceras de seguridad del frontend", async ({ request }) => {
  const headers = (await request.get("/login")).headers();
  expect(headers["content-security-policy"]).toMatch(/script-src 'self' 'nonce-[^']+'/);
  expect(headers["content-security-policy"]).not.toContain("unsafe-eval");
  expect(headers["x-frame-options"]).toBe("DENY");
  expect(headers["x-powered-by"]).toBeUndefined();
});

/** TOTP estándar (RFC 6238) sin dependencias. */
function totp(secret: string, offset: number): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secret.trim()]
    .map((c) => alphabet.indexOf(c).toString(2).padStart(5, "0"))
    .join("");
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000) + offset));
  const hash = createHmac("sha1", key).update(counter).digest();
  const start = hash[19] & 15;
  return String((hash.readUInt32BE(start) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}
