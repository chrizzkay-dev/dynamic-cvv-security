"use client";

import { useState } from "react";

import { EventStatusPill, EventTable } from "@/components/EventTable";
import { Button, Dialog, Empty, ErrorNotice, Field, Loading } from "@/components/ui";
import { useResource } from "@/hooks/useResource";
import {
  detailLabel,
  ENVIRONMENTS,
  EVENT_STATUS,
  EVENT_TYPES,
  formatDateTime,
} from "@/services/labels";
import type { EventPage, SecurityEvent } from "@/types/api";

const PAGE_SIZE = 15;

/** Listado con filtros, paginación y detalle; sirve al historial y a administración. */
export function EventBrowser({ path, showUser = false }: { path: string; showUser?: boolean }) {
  const [type, setType] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<SecurityEvent>();

  const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
  if (type) query.set("event_type", type);
  if (status) query.set("status", status);
  const { data, error, loading, reload } = useResource<EventPage>(`${path}?${query}`);
  const pages = Math.max(1, Math.ceil((data?.total ?? 0) / PAGE_SIZE));

  function filter(change: () => void) {
    change();
    setPage(1);
  }

  return (
    <div className="space-y-5">
      <div className="grid max-w-xl gap-4 sm:grid-cols-2">
        <Field label="Tipo de evento">
          {(props) => (
            <select
              {...props}
              className="control"
              value={type}
              onChange={(e) => filter(() => setType(e.target.value))}
            >
              <option value="">Todos</option>
              {Object.entries(EVENT_TYPES).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
        <Field label="Estado">
          {(props) => (
            <select
              {...props}
              className="control"
              value={status}
              onChange={(e) => filter(() => setStatus(e.target.value))}
            >
              <option value="">Todos</option>
              {Object.entries(EVENT_STATUS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          )}
        </Field>
      </div>

      {error ? (
        <ErrorNotice error={error} onRetry={reload} />
      ) : !data ? (
        <Loading label="Cargando eventos" />
      ) : data.items.length === 0 ? (
        <Empty title="No hay eventos que mostrar">
          {type || status ? "Pruebe con otros filtros." : "Aparecerán aquí a medida que use la aplicación."}
        </Empty>
      ) : (
        <div aria-busy={loading} className={loading ? "opacity-60" : ""}>
          <EventTable events={data.items} showUser={showUser} onSelect={setSelected} />
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-slate">
              Página {page} de {pages}, {data.total} eventos
            </p>
            <div className="flex gap-2">
              <Button variant="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                Anterior
              </Button>
              <Button variant="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>
                Siguiente
              </Button>
            </div>
          </div>
        </div>
      )}

      {selected && (
        <Dialog
          title={EVENT_TYPES[selected.event_type] ?? selected.event_type}
          onClose={() => setSelected(undefined)}
        >
          <dl className="space-y-3">
            {(
              [
                ["Estado", <EventStatusPill key="s" event={selected} />],
                ["Detalle", detailLabel(selected.detail) || "Sin detalle"],
                ["Tarjeta", selected.card_alias ?? "No aplica"],
                ["Fecha", formatDateTime(selected.created_at)],
                ["Entorno", ENVIRONMENTS[selected.environment] ?? selected.environment],
                ["ID de evento", selected.id],
                ["ID de solicitud", selected.request_id],
              ] as const
            ).map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm text-slate">{label}</dt>
                <dd className="break-all">{value}</dd>
              </div>
            ))}
          </dl>
          <Button className="mt-6" variant="secondary" onClick={() => setSelected(undefined)}>
            Cerrar
          </Button>
        </Dialog>
      )}
    </div>
  );
}
