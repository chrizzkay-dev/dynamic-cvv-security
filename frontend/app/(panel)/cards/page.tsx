"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Button, Dialog, Empty, ErrorNotice, Field, Loading, PageHeader, Pill } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import { endOfMonth, formatDateTime, formatExpiry } from "@/services/labels";
import type { Card } from "@/types/api";

const monthsAhead = (months: number) => {
  const now = new Date();
  return new Date(Date.UTC(now.getFullYear(), now.getMonth() + months, 1))
    .toISOString()
    .slice(0, 7);
};

function CardForm({ card, onDone, onClose }: { card?: Card; onDone: () => void; onClose: () => void }) {
  const [alias, setAlias] = useState(card?.alias ?? "");
  const [month, setMonth] = useState(monthsAhead(36));
  const { pending, error, run } = useAction();

  async function submit(event: FormEvent) {
    event.preventDefault();
    const done = await run(async () => {
      if (card) await api("PATCH", `/cards/${card.id}`, { alias });
      else
        await api("POST", "/cards", {
          alias,
          network: "VISA_SIM",
          expiration_date: endOfMonth(month),
        });
    });
    if (done) onDone();
  }

  return (
    <Dialog title={card ? "Cambiar alias" : "Crear tarjeta ficticia"} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Alias" hint="Un nombre para reconocerla. No escriba números de tarjeta.">
          {(props) => (
            <input
              {...props}
              className="control"
              autoComplete="off"
              required
              maxLength={60}
              value={alias}
              onChange={(e) => setAlias(e.target.value)}
            />
          )}
        </Field>
        {!card && (
          <>
            <Field label="Red" hint="Mastercard queda reservada para una integración futura.">
              {(props) => (
                <select {...props} className="control" defaultValue="VISA_SIM">
                  <option value="VISA_SIM">Visa (simulada)</option>
                </select>
              )}
            </Field>
            <Field label="Vencimiento">
              {(props) => (
                <input
                  {...props}
                  type="month"
                  className="control"
                  required
                  min={monthsAhead(1)}
                  max={monthsAhead(228)}
                  value={month}
                  onChange={(e) => setMonth(e.target.value)}
                />
              )}
            </Field>
            <p className="text-sm text-slate">
              El identificador lo genera el sistema y no es un número de tarjeta.
            </p>
          </>
        )}
        <ErrorNotice error={error} />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" pending={pending}>
            {card ? "Guardar alias" : "Crear tarjeta"}
          </Button>
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function DeleteDialog({ card, onDone, onClose }: { card: Card; onDone: () => void; onClose: () => void }) {
  const { pending, error, run } = useAction();
  return (
    <Dialog title={`Eliminar "${card.alias}"`} onClose={onClose}>
      <div className="space-y-4">
        <p>
          Se eliminarán la tarjeta y sus códigos simulados. No se puede deshacer. Los eventos del
          historial se conservan.
        </p>
        <ErrorNotice error={error} />
        <div className="flex flex-wrap gap-2">
          <Button
            variant="danger"
            pending={pending}
            onClick={async () => {
              if (await run(() => api("DELETE", `/cards/${card.id}`))) onDone();
            }}
          >
            Eliminar tarjeta
          </Button>
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
        </div>
      </div>
    </Dialog>
  );
}

export default function CardsPage() {
  const { data: cards, error, reload } = useResource<Card[]>("/cards");
  const [dialog, setDialog] = useState<{ kind: "create" | "edit" | "delete"; card?: Card }>();
  const toggle = useAction();
  const close = () => setDialog(undefined);
  const done = () => {
    close();
    void reload();
  };

  return (
    <>
      <PageHeader
        title="Mis tarjetas"
        action={
          <Button onClick={() => setDialog({ kind: "create" })}>
            <Plus aria-hidden className="size-5" />
            Crear tarjeta
          </Button>
        }
      >
        Tarjetas inventadas para hacer pruebas. No sirven para pagar.
      </PageHeader>
      <div className="space-y-4">
        <ErrorNotice error={error} onRetry={reload} />
        <ErrorNotice error={toggle.error} />
        {!cards && !error && <Loading label="Cargando tarjetas" />}
        {cards?.length === 0 && (
          <Empty title="Todavía no tiene tarjetas ficticias">
            Cree la primera para generar códigos simulados.
          </Empty>
        )}
        {!!cards?.length && (
          <ul className="divide-y divide-line rounded-lg border border-line bg-white">
            {cards.map((card) => (
              <li
                key={card.id}
                className="grid grid-cols-1 gap-4 p-5 lg:grid-cols-[1fr_auto] lg:items-center"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-3">
                    <h2 className="truncate">{card.alias}</h2>
                    <Pill tone={card.status === "active" ? "good" : "neutral"}>
                      {card.status === "active" ? "Activa" : "Desactivada"}
                    </Pill>
                  </div>
                  <dl className="mt-2 flex flex-wrap gap-x-7 gap-y-2">
                    {[
                      ["Red", "Visa (simulada)"],
                      ["Identificador ficticio", card.test_identifier],
                      ["Vencimiento", formatExpiry(card.expiration_date)],
                      ["Creada", formatDateTime(card.created_at)],
                    ].map(([label, value]) => (
                      <div key={label}>
                        <dt className="text-sm text-slate">{label}</dt>
                        <dd className="tabular-nums">{value}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
                <div className="flex flex-wrap gap-2">
                  {card.status === "active" && (
                    <Link
                      href={`/generator?card=${card.id}`}
                      className="inline-flex min-h-11 items-center rounded-md bg-navy px-4 font-semibold text-white hover:bg-navy-soft"
                    >
                      Usar
                    </Link>
                  )}
                  <Button variant="secondary" onClick={() => setDialog({ kind: "edit", card })}>
                    Cambiar alias
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={toggle.pending}
                    onClick={() =>
                      toggle.run(async () => {
                        const status = card.status === "active" ? "disabled" : "active";
                        await api("PATCH", `/cards/${card.id}`, { status });
                        await reload();
                      })
                    }
                  >
                    {card.status === "active" ? "Desactivar" : "Activar"}
                  </Button>
                  <Button variant="danger" onClick={() => setDialog({ kind: "delete", card })}>
                    Eliminar
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      {dialog?.kind === "delete" ? (
        <DeleteDialog card={dialog.card!} onDone={done} onClose={close} />
      ) : (
        dialog && <CardForm card={dialog.card} onDone={done} onClose={close} />
      )}
    </>
  );
}
