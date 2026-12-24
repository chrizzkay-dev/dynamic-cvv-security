import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

import AdministrationPage from "@/app/(panel)/administration/page";
import CardsPage from "@/app/(panel)/cards/page";
import DashboardPage from "@/app/(panel)/dashboard/page";
import GeneratorPage from "@/app/(panel)/generator/page";
import HistoryPage from "@/app/(panel)/history/page";
import ValidationPage from "@/app/(panel)/validation/page";
import { Shell } from "@/components/Shell";
import { SessionProvider } from "@/hooks/useSession";

import { card, event, Fail, mockApi, settings, user } from "./server";

const nav = vi.hoisted(() => ({ replace: vi.fn(), path: "/cards" }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: nav.replace }),
  usePathname: () => nav.path,
  useSearchParams: () => new URLSearchParams(),
}));

beforeEach(() => nav.replace.mockClear());

const dashboard = {
  stats: {
    total_cards: 2,
    codes_generated: 9,
    codes_active: 1,
    codes_accepted: 4,
    codes_expired: 3,
    validations_rejected: 5,
  },
  recent_events: [event],
  environment: {
    operating_mode: "simulation",
    banner: "",
    providers: [{ name: "visa_mock", label: "Visa", status: "mock", detail: "Sin Visa" }],
  },
};

test("dashboard muestra totales, eventos y modo", async () => {
  mockApi({ "GET /dashboard": dashboard });
  render(<DashboardPage />);
  expect(await screen.findByTestId("codes_generated")).toHaveTextContent("9");
  expect(screen.getByTestId("validations_rejected")).toHaveTextContent("5");
  expect(screen.getByText("Código incorrecto")).toBeInTheDocument();
  expect(screen.getByText("Simulación personal")).toBeInTheDocument();
  expect(screen.getByText("Ficticio")).toBeInTheDocument();
});

test("dashboard muestra el error y permite reintentar", async () => {
  let ok = false;
  mockApi({ "GET /dashboard": () => (ok ? dashboard : new Fail(500, "internal_error")) });
  render(<DashboardPage />);
  expect(await screen.findByRole("alert")).toHaveTextContent("req-1");
  ok = true;
  await userEvent.click(screen.getByRole("button", { name: "Reintentar" }));
  expect(await screen.findByTestId("total_cards")).toBeInTheDocument();
});

test("navegación: sección activa y administración solo para administradores", async () => {
  mockApi({ "GET /auth/me": user });
  const { unmount } = render(
    <SessionProvider>
      <Shell>contenido</Shell>
    </SessionProvider>,
  );
  const menu = await screen.findByRole("navigation", { name: "Principal" });
  expect(within(menu).getAllByRole("link")).toHaveLength(7);
  expect(within(menu).getByText("Mis tarjetas")).toHaveAttribute("aria-current", "page");
  expect(within(menu).queryByText("Administración")).toBeNull();
  unmount();

  mockApi({ "GET /auth/me": { ...user, role: "admin" } });
  render(
    <SessionProvider>
      <Shell>contenido</Shell>
    </SessionProvider>,
  );
  expect(await screen.findByText("Administración")).toBeInTheDocument();
});

test.each([
  [true, "La tarjeta de prueba está inscrita."],
  [false, "La tarjeta de prueba no está inscrita."],
  [null, null],
])("la consulta a Visa muestra la inscripción: %s", async (enrolled, text) => {
  const visa = { provider: "visa_sandbox", status: "ready", missing_configuration: [] };
  mockApi({
    "GET /auth/me": { ...user, role: "admin" },
    "GET /admin/overview": {
      users_total: 1,
      users_active: 1,
      users_with_mfa: 0,
      stats: dashboard.stats,
    },
    "GET /admin/users": [],
    "GET /admin/security-events": { items: [], total: 0 },
    "GET /visa/status": {
      ...visa,
      capabilities: [{ operation: "inquiry", supported: true, detail: "" }],
    },
    "POST /visa/inquiry": {
      operation: "inquiry",
      transaction_id: "1",
      action_code: "00",
      items_returned: null,
      enrolled,
      notice: "Aviso",
    },
  });
  render(
    <SessionProvider>
      <AdministrationPage />
    </SessionProvider>,
  );
  await userEvent.click(await screen.findByRole("button", { name: /Consultar inscripción/ }));
  expect(await screen.findByText(/código de acción 00/)).toBeInTheDocument();
  if (text) expect(screen.getByText(text)).toBeInTheDocument();
  else expect(screen.queryByText(/La tarjeta de prueba/)).toBeNull();
});

test("sin sesión redirige al inicio de sesión", async () => {
  mockApi({
    "GET /auth/me": new Fail(401, "not_authenticated"),
    "POST /auth/refresh": new Fail(401, "session_expired"),
  });
  render(<SessionProvider>privado</SessionProvider>);
  await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/login"));
  expect(screen.queryByText("privado")).toBeNull();
});

test("crea una tarjeta con el último día del mes elegido", async () => {
  let cards: unknown[] = [];
  const calls = mockApi({
    "GET /cards": () => cards,
    "POST /cards": () => {
      cards = [card];
      return card;
    },
  });
  render(<CardsPage />);
  expect(await screen.findByText("Todavía no tiene tarjetas ficticias")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Crear tarjeta" }));
  const dialog = screen.getByRole("dialog");
  await userEvent.type(within(dialog).getByLabelText("Alias"), "Pruebas");
  fireEvent.change(within(dialog).getByLabelText("Vencimiento"), { target: { value: "2028-02" } });
  await userEvent.click(within(dialog).getByRole("button", { name: "Crear tarjeta" }));
  expect(await screen.findByText(card.test_identifier)).toBeInTheDocument();
  expect(calls.find((c) => c.key === "POST /cards")?.body).toEqual({
    alias: "Pruebas",
    network: "VISA_SIM",
    expiration_date: "2028-02-29",
  });
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("muestra el rechazo del servidor al crear una tarjeta", async () => {
  mockApi({ "GET /cards": [], "POST /cards": new Fail(422, "invalid_request", "No válido.") });
  render(<CardsPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Crear tarjeta" }));
  const dialog = screen.getByRole("dialog");
  await userEvent.type(within(dialog).getByLabelText("Alias"), "x");
  await userEvent.click(within(dialog).getByRole("button", { name: "Crear tarjeta" }));
  expect(await within(dialog).findByRole("alert")).toHaveTextContent("No válido.");
});

const record = {
  id: "code-1",
  card_id: "card-1",
  status: "active",
  created_at: "2026-12-01T10:00:00Z",
  expires_at: "2026-12-01T11:00:00Z",
  consumed_at: null,
};

test("genera un código, descuenta el tiempo y lo marca vencido", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  mockApi({
    "GET /cards": [card],
    "GET /system/settings": settings,
    "POST /cvv/generate": { ...record, code: "042" },
    "GET /cvv/status/code-1": { ...record, status: "expired" },
  });
  render(<GeneratorPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Generar código simulado" }));
  expect(await screen.findByTestId("simulated-code")).toHaveTextContent("042");
  expect(screen.getByText("SIMULADO")).toBeInTheDocument();
  expect(screen.getByRole("timer")).toHaveTextContent(/^(01:00:00|00:59:5\d)$/);
  act(() => vi.advanceTimersByTime(30 * 60_000));
  expect(screen.getByRole("timer")).toHaveTextContent(/^00:(30:00|29:5\d)$/);
  act(() => vi.advanceTimersByTime(31 * 60_000));
  expect(screen.getByRole("timer")).toHaveTextContent("00:00:00");
  expect(await screen.findByText("Vencido")).toBeInTheDocument();
});

test("no permite generar con una tarjeta desactivada", async () => {
  mockApi({ "GET /cards": [{ ...card, status: "disabled" }], "GET /system/settings": settings });
  render(<GeneratorPage />);
  expect(await screen.findByRole("button", { name: "Generar código simulado" })).toBeDisabled();
});

test.each([
  [{ accepted: true, result: "valid", message: "Válido y consumido" }, "Código aceptado"],
  [{ accepted: false, result: "already_used", message: "Ya utilizado" }, "Código rechazado"],
])("validación: %o", async (reply, title) => {
  const calls = mockApi({ "GET /cards": [card], "POST /cvv/validate": reply });
  render(<ValidationPage />);
  await userEvent.type(await screen.findByLabelText("Código simulado"), "123");
  await userEvent.click(screen.getByRole("button", { name: "Validar código" }));
  expect(await screen.findByText(title)).toBeInTheDocument();
  expect(screen.getByTestId("outcome")).toHaveTextContent(reply.message);
  expect(calls.at(-1)?.body).toEqual({ card_id: "card-1", code: "123" });
});

test("validación: distingue solicitud inválida y límite de peticiones", async () => {
  let reply = new Fail(422, "invalid_request");
  mockApi({ "GET /cards": [card], "POST /cvv/validate": () => reply });
  render(<ValidationPage />);
  await userEvent.type(await screen.findByLabelText("Código simulado"), "12A");
  await userEvent.click(screen.getByRole("button", { name: "Validar código" }));
  expect(await screen.findByTestId("outcome")).toHaveTextContent("exactamente 3 dígitos");
  reply = new Fail(429, "rate_limited", "Demasiadas solicitudes.");
  await userEvent.click(screen.getByRole("button", { name: "Validar código" }));
  expect(await screen.findByText("Demasiadas solicitudes.")).toBeInTheDocument();
  expect(screen.queryByTestId("outcome")).toBeNull();
});

test("el caso de tarjeta desactivada la reactiva aunque falle la validación", async () => {
  const calls = mockApi({
    "GET /cards": [card],
    "POST /cvv/generate": { ...record, code: "042" },
    "PATCH /cards/card-1": card,
    "POST /cvv/validate": new Fail(500, "internal_error"),
  });
  render(<ValidationPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Probar: Tarjeta desactivada" }));
  await screen.findByRole("alert");
  expect(calls.at(-1)).toMatchObject({ key: "PATCH /cards/card-1", body: { status: "active" } });
});

test("historial: tabla, detalle y estado vacío", async () => {
  let items = [event];
  mockApi({ "GET /history": () => ({ items, total: items.length, page: 1, page_size: 15 }) });
  render(<HistoryPage />);
  await userEvent.click(await screen.findByRole("button", { name: "Validación de código" }));
  expect(within(screen.getByRole("dialog")).getByText(event.request_id)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Cerrar" }));
  items = [];
  await userEvent.selectOptions(screen.getByLabelText("Estado"), "success");
  expect(await screen.findByText("No hay eventos que mostrar")).toBeInTheDocument();
});
