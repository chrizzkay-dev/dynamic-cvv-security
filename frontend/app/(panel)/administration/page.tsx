"use client";

import { useState } from "react";

import { EventBrowser } from "@/components/EventBrowser";
import { StatStrip } from "@/components/StatStrip";
import { Button, ErrorNotice, Loading, Notice, PageHeader, Pill } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import type { AdminOverview, User, VisaResult, VisaStatus } from "@/types/api";

const OPERATIONS: Record<string, string> = {
  generate: "Generar dCVV2",
  enroll: "Inscribir tarjeta",
  unenroll: "Dar de baja",
  inquiry: "Consultar inscripción",
  authenticate: "Autenticar dCVV2",
};

function Users() {
  const me = useSession().user;
  const { data: users, error, reload } = useResource<User[]>("/admin/users");
  const action = useAction();
  if (error) return <ErrorNotice error={error} onRetry={reload} />;
  if (!users) return <Loading label="Cargando cuentas" />;
  return (
    <div className="space-y-3">
      <ErrorNotice error={action.error} />
      <ul className="divide-y divide-line rounded-lg border border-line bg-white">
        {users.map((user) => (
          <li key={user.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
            <div className="min-w-0">
              <p className="font-medium">{user.username}</p>
              <p className="truncate text-sm text-slate">{user.email}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {user.role === "admin" && <Pill tone="neutral">Administrador</Pill>}
              <Pill tone={user.mfa_enabled ? "good" : "neutral"}>
                {user.mfa_enabled ? "Con dos pasos" : "Sin dos pasos"}
              </Pill>
              <Pill tone={user.status === "active" ? "good" : "bad"}>
                {user.status === "active" ? "Activa" : "Desactivada"}
              </Pill>
              {user.id !== me.id && (
                <Button
                  variant={user.status === "active" ? "danger" : "secondary"}
                  disabled={action.pending}
                  aria-label={`${user.status === "active" ? "Desactivar" : "Activar"} ${user.username}`}
                  onClick={() =>
                    action.run(async () => {
                      const status = user.status === "active" ? "disabled" : "active";
                      await api("PATCH", `/admin/users/${user.id}`, { status });
                      await reload();
                    })
                  }
                >
                  {user.status === "active" ? "Desactivar" : "Activar"}
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function VisaPanel() {
  const { data: visa, error, reload } = useResource<VisaStatus>("/visa/status");
  const [result, setResult] = useState<VisaResult>();
  const action = useAction();
  if (error) return <ErrorNotice error={error} onRetry={reload} />;
  if (!visa) return <Loading />;
  const usable = visa.status === "mock" || visa.status === "ready";
  return (
    <div className="space-y-4">
      {visa.status === "mock" && (
        <Notice>Proveedor ficticio: las respuestas son inventadas y no se contacta con Visa.</Notice>
      )}
      {visa.status === "disabled" && <Notice>La integración con Visa está desactivada.</Notice>}
      {visa.status === "misconfigured" && (
        <Notice tone="error" title="Faltan datos para usar el Sandbox">
          <p>{visa.missing_configuration.join(", ")}</p>
        </Notice>
      )}
      <ul className="divide-y divide-line rounded-lg border border-line bg-white">
        {visa.capabilities.map((capability) => (
          <li
            key={capability.operation}
            className="flex flex-wrap items-center justify-between gap-3 p-4"
          >
            <div className="min-w-0">
              <p className="font-medium">{OPERATIONS[capability.operation]}</p>
              <p className="text-sm break-all text-slate">{capability.detail}</p>
            </div>
            {capability.supported ? (
              <Button
                variant="secondary"
                aria-label={`Probar: ${OPERATIONS[capability.operation]}`}
                disabled={!usable || action.pending}
                onClick={() =>
                  action.run(async () => {
                    setResult(undefined);
                    setResult(
                      await api<VisaResult>("POST", `/visa/${capability.operation}`, {
                        provider: visa.provider,
                      }),
                    );
                  })
                }
              >
                Probar
              </Button>
            ) : (
              <Pill tone="neutral">No disponible</Pill>
            )}
          </li>
        ))}
      </ul>
      <ErrorNotice error={action.error} />
      {result && (
        <Notice title={`${OPERATIONS[result.operation]}: ${result.notice}`}>
          {result.enrolled !== null && (
            <p className="font-semibold">
              {result.enrolled
                ? "La tarjeta de prueba está inscrita."
                : "La tarjeta de prueba no está inscrita."}
            </p>
          )}
          <p className="break-all">
            Transacción {result.transaction_id ?? "sin informar"}, código de acción{" "}
            {result.action_code ?? "sin informar"}
            {result.items_returned !== null && `, ${result.items_returned} códigos recibidos (no se muestran)`}
          </p>
        </Notice>
      )}
    </div>
  );
}

export default function AdministrationPage() {
  const isAdmin = useSession().user.role === "admin";
  if (!isAdmin) {
    return (
      <>
        <PageHeader title="Administración" />
        <Notice tone="error">Esta sección requiere el rol de administrador.</Notice>
      </>
    );
  }
  return <Administration />;
}

function Administration() {
  const { data, error, reload } = useResource<AdminOverview>("/admin/overview");
  return (
    <>
      <PageHeader title="Administración">Actividad de todas las cuentas.</PageHeader>
      <div className="space-y-10">
        <section aria-label="Resumen" className="space-y-3">
          <ErrorNotice error={error} onRetry={reload} />
          {!data && !error && <Loading />}
          {data && (
            <>
              <p>
                {data.users_total} cuentas: {data.users_active} activas y {data.users_with_mfa} con
                verificación en dos pasos.
              </p>
              <StatStrip stats={data.stats} />
            </>
          )}
        </section>
        <section aria-labelledby="cuentas">
          <h2 id="cuentas" className="mb-3">
            Cuentas
          </h2>
          <Users />
        </section>
        <section aria-labelledby="visa">
          <h2 id="visa" className="mb-3">
            Integración con Visa
          </h2>
          <VisaPanel />
        </section>
        <section aria-labelledby="auditoria">
          <h2 id="auditoria" className="mb-3">
            Eventos de seguridad
          </h2>
          <EventBrowser path="/admin/security-events" showUser />
        </section>
      </div>
    </>
  );
}
