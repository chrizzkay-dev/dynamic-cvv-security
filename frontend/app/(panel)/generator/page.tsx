"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { CardBack } from "@/components/CardBack";
import { CardPicker, NoCards } from "@/components/CardPicker";
import { Button, ErrorNotice, Field, Loading, PageHeader, Pill } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { useCountdown } from "@/hooks/useCountdown";
import { useResource } from "@/hooks/useResource";
import { api } from "@/services/api";
import { CODE_STATUS, formatDateTime, TTL_OPTIONS, ttlLabel } from "@/services/labels";
import type { Card, CodeRecord, GeneratedCode, SimulationSettings } from "@/types/api";

const VALIDATION_STATE: Record<string, string> = {
  active: "Pendiente de validar",
  consumed: "Validado correctamente",
  locked: "Rechazado por intentos fallidos",
  expired: "Venció sin validarse",
  invalidated: "Invalidado sin validarse",
};

function Generator({ cards, defaultTtl }: { cards: Card[]; defaultTtl: number }) {
  const requested = useSearchParams().get("card");
  const [cardId, setCardId] = useState(
    cards.find((c) => c.id === requested)?.id ?? cards[0].id,
  );
  const [ttl, setTtl] = useState(defaultTtl);
  // El código solo existe en memoria: al salir de la página se pierde.
  const [current, setCurrent] = useState<{ code: GeneratedCode; deadline: number }>();
  const { pending, error, run } = useAction();

  const card = cards.find((c) => c.id === cardId)!;
  const code = current?.code;
  const active = code?.status === "active";
  const remaining = useCountdown(active ? current!.deadline : null);
  const total = code ? Date.parse(code.expires_at) - Date.parse(code.created_at) : 0;
  const elapsed = active && remaining === 0;

  const merge = useCallback(
    (record: CodeRecord) =>
      setCurrent((c) => (c?.code.id === record.id ? { ...c, code: { ...c.code, ...record } } : c)),
    [],
  );

  // Actualiza el estado al vencer y al volver a la pestaña.
  const codeId = code?.id;
  useEffect(() => {
    if (!codeId) return;
    const sync = () => {
      api<CodeRecord>("GET", `/cvv/status/${codeId}`).then(merge, () => undefined);
    };
    if (elapsed) sync();
    window.addEventListener("focus", sync);
    return () => window.removeEventListener("focus", sync);
  }, [codeId, elapsed, merge]);

  const generate = () =>
    run(async () => {
      setCurrent(undefined);
      const generated = await api<GeneratedCode>("POST", "/cvv/generate", {
        card_id: cardId,
        ttl_hours: ttl,
      });
      const lifetime = Date.parse(generated.expires_at) - Date.parse(generated.created_at);
      setCurrent({ code: generated, deadline: Date.now() + lifetime });
    });

  const close = (action: "invalidate" | "expire") =>
    run(async () => merge(await api<CodeRecord>("POST", `/cvv/${action}`, { code_id: codeId })));

  return (
    <div className="grid grid-cols-1 gap-8 xl:grid-cols-[minmax(0,28rem)_1fr]">
      <div className="space-y-5">
        <CardBack
          alias={card.alias}
          identifier={card.test_identifier}
          code={code?.code}
          remaining={remaining}
          total={total}
          active={active && !elapsed}
        />
        {code && (
          <>
            <dl className="grid grid-cols-2 gap-4" aria-live="polite">
              <div>
                <dt className="text-sm text-slate">Estado del código</dt>
                <dd>
                  <Pill tone={active ? "good" : code.status === "consumed" ? "neutral" : "bad"}>
                    {CODE_STATUS[code.status]}
                  </Pill>
                </dd>
              </div>
              <div>
                <dt className="text-sm text-slate">Validación</dt>
                <dd>{VALIDATION_STATE[code.status]}</dd>
              </div>
              <div>
                <dt className="text-sm text-slate">Generado</dt>
                <dd>{formatDateTime(code.created_at)}</dd>
              </div>
              <div>
                <dt className="text-sm text-slate">Vence</dt>
                <dd>{formatDateTime(code.expires_at)}</dd>
              </div>
            </dl>
            {active && (
              <div className="flex flex-wrap gap-2">
                <Link
                  href={`/validation?card=${cardId}`}
                  className="inline-flex min-h-11 items-center rounded-md bg-navy px-4 font-semibold text-white hover:bg-navy-soft"
                >
                  Ir a validar
                </Link>
                <Button variant="secondary" pending={pending} onClick={() => close("expire")}>
                  Forzar vencimiento
                </Button>
                <Button variant="danger" pending={pending} onClick={() => close("invalidate")}>
                  Invalidar
                </Button>
              </div>
            )}
          </>
        )}
      </div>

      <div className="panel h-fit space-y-5">
        <CardPicker
          cards={cards}
          value={cardId}
          disabled={pending}
          onChange={(id) => {
            setCardId(id);
            setCurrent(undefined);
          }}
        />
        <Field
          label="Vigencia"
          hint="Valores de la simulación. En el servicio real, la vigencia la fija el emisor con Visa."
        >
          {(props) => (
            <select
              {...props}
              className="control"
              value={ttl}
              onChange={(e) => setTtl(Number(e.target.value))}
            >
              {TTL_OPTIONS.map((hours) => (
                <option key={hours} value={hours}>
                  {ttlLabel(hours)}
                </option>
              ))}
            </select>
          )}
        </Field>
        <ErrorNotice error={error} />
        <Button pending={pending} disabled={card.status !== "active"} onClick={generate}>
          Generar código simulado
        </Button>
        {card.status !== "active" && (
          <p className="text-slate">Active la tarjeta en Mis tarjetas para generar códigos.</p>
        )}
        <p className="text-sm text-slate">
          El código es un número aleatorio. No usa el algoritmo dCVV2 de Visa. Se muestra una sola
          vez y, al generar otro, el anterior deja de ser válido.
        </p>
      </div>
    </div>
  );
}

export default function GeneratorPage() {
  const cards = useResource<Card[]>("/cards");
  const settings = useResource<SimulationSettings>("/system/settings");
  const error = cards.error ?? settings.error;
  return (
    <>
      <PageHeader title="Generador CVV">
        Genere un código simulado de un solo uso y observe cómo caduca.
      </PageHeader>
      {error ? (
        <ErrorNotice
          error={error}
          onRetry={() => {
            void cards.reload();
            void settings.reload();
          }}
        />
      ) : !cards.data || !settings.data ? (
        <Loading />
      ) : cards.data.length === 0 ? (
        <NoCards />
      ) : (
        <Suspense fallback={<Loading />}>
          <Generator cards={cards.data} defaultTtl={settings.data.default_ttl_hours} />
        </Suspense>
      )}
    </>
  );
}
