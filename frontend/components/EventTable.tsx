import { Pill } from "@/components/ui";
import {
  detailLabel,
  ENVIRONMENTS,
  EVENT_STATUS,
  EVENT_TYPES,
  formatDateTime,
} from "@/services/labels";
import type { SecurityEvent } from "@/types/api";

const TONE = { success: "good", rejected: "bad", info: "neutral" } as const;

export function EventStatusPill({ event }: { event: SecurityEvent }) {
  return <Pill tone={TONE[event.event_status]}>{EVENT_STATUS[event.event_status]}</Pill>;
}

function Identifier({ value }: { value: string }) {
  return (
    <span title={value} className="tabular-nums">
      <span aria-hidden>{value.slice(0, 8)}</span>
      <span className="sr-only">{value}</span>
    </span>
  );
}

export function EventTable({
  events,
  showUser = false,
  onSelect,
}: {
  events: SecurityEvent[];
  showUser?: boolean;
  onSelect?: (event: SecurityEvent) => void;
}) {
  const head = "px-3 py-2.5 font-semibold";
  const cell = "px-3 py-3 align-top";
  return (
    <div className="relative overflow-x-auto rounded-lg border border-line bg-white" tabIndex={0} role="region" aria-label="Tabla de eventos">
      <table className="w-full min-w-3xl text-left text-[0.95rem]">
        <thead className="border-b border-line text-sm text-slate">
          <tr>
            <th className={head}>Evento</th>
            {showUser && <th className={head}>Usuario</th>}
            <th className={head}>Tarjeta</th>
            <th className={head}>Estado</th>
            <th className={head}>Fecha</th>
            <th className={head}>Entorno</th>
            <th className={head}>ID de evento</th>
            <th className={head}>ID de solicitud</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {events.map((event) => (
            <tr key={event.id}>
              <td className={cell}>
                {onSelect ? (
                  <button
                    type="button"
                    className="text-left font-medium underline decoration-line underline-offset-4 hover:decoration-navy"
                    onClick={() => onSelect(event)}
                  >
                    {EVENT_TYPES[event.event_type] ?? event.event_type}
                  </button>
                ) : (
                  <span className="font-medium">
                    {EVENT_TYPES[event.event_type] ?? event.event_type}
                  </span>
                )}
                {event.detail && (
                  <span className="block text-sm text-slate">{detailLabel(event.detail)}</span>
                )}
              </td>
              {showUser && <td className={cell}>{event.username ?? "Desconocido"}</td>}
              <td className={cell}>{event.card_alias ?? "No aplica"}</td>
              <td className={cell}>
                <EventStatusPill event={event} />
              </td>
              <td className={`${cell} whitespace-nowrap`}>{formatDateTime(event.created_at)}</td>
              <td className={cell}>{ENVIRONMENTS[event.environment] ?? event.environment}</td>
              <td className={cell}>
                <Identifier value={event.id} />
              </td>
              <td className={cell}>
                <Identifier value={event.request_id} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
