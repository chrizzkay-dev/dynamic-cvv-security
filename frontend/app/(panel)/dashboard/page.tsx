"use client";

import Link from "next/link";

import { EventTable } from "@/components/EventTable";
import { ProviderList } from "@/components/ProviderList";
import { StatStrip } from "@/components/StatStrip";
import { Empty, ErrorNotice, Loading, PageHeader } from "@/components/ui";
import { useResource } from "@/hooks/useResource";
import type { Dashboard } from "@/types/api";

export default function DashboardPage() {
  const { data, error, reload } = useResource<Dashboard>("/dashboard");
  return (
    <>
      <PageHeader title="Dashboard">Actividad de sus tarjetas y códigos ficticios.</PageHeader>
      <ErrorNotice error={error} onRetry={reload} />
      {!data && !error && <Loading />}
      {data && (
        <div className="space-y-8">
          <StatStrip stats={data.stats} />
          <section aria-labelledby="eventos">
            <div className="mb-3 flex items-baseline justify-between gap-4">
              <h2 id="eventos">Eventos de seguridad recientes</h2>
              <Link href="/history" className="font-semibold text-green underline">
                Ver historial
              </Link>
            </div>
            {data.recent_events.length ? (
              <EventTable events={data.recent_events} />
            ) : (
              <Empty title="Sin eventos todavía" />
            )}
          </section>
          <section aria-labelledby="integraciones" className="panel max-w-2xl">
            <h2 id="integraciones">Integraciones</h2>
            <p className="mt-1 mb-5">
              Modo de operación actual:{" "}
              <strong>
                {data.environment.operating_mode === "simulation"
                  ? "Simulación personal"
                  : "Emisor (Visa Sandbox)"}
              </strong>
            </p>
            <ProviderList providers={data.environment.providers} />
          </section>
        </div>
      )}
    </>
  );
}
