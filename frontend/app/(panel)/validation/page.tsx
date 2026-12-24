"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { CardPicker, NoCards } from "@/components/CardPicker";
import { Button, ErrorNotice, Field, Loading, Notice, PageHeader } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { useResource } from "@/hooks/useResource";
import { SCENARIOS, validate, type Outcome } from "@/services/scenarios";
import type { Card } from "@/types/api";

function Validator({ cards }: { cards: Card[] }) {
  const requested = useSearchParams().get("card");
  const [cardId, setCardId] = useState(
    cards.find((c) => c.id === requested)?.id ?? cards[0].id,
  );
  const [code, setCode] = useState("");
  const [outcome, setOutcome] = useState<Outcome & { source: string }>();
  const { pending, error, run } = useAction();
  const card = cards.find((c) => c.id === cardId)!;

  const execute = (source: string, action: () => Promise<Outcome>) =>
    run(async () => {
      setOutcome(undefined);
      setOutcome({ ...(await action()), source });
    });

  function submit(event: FormEvent) {
    event.preventDefault();
    void execute("Validación manual", () => validate(cardId, code));
  }

  return (
    <div className="grid grid-cols-1 gap-8 xl:grid-cols-[minmax(0,26rem)_1fr]">
      <div className="space-y-5">
        <form onSubmit={submit} className="panel space-y-5">
          <CardPicker
            cards={cards}
            value={cardId}
            disabled={pending}
            onChange={(id) => {
              setCardId(id);
              setOutcome(undefined);
            }}
          />
          <Field
            label="Código simulado"
            hint="Los 3 dígitos del generador. Nunca escriba el CVV de una tarjeta real."
          >
            {(props) => (
              <input
                {...props}
                className="control text-2xl font-bold tracking-[0.2em] tabular-nums"
                autoComplete="off"
                inputMode="numeric"
                maxLength={8}
                required
                value={code}
                onChange={(e) => setCode(e.target.value)}
              />
            )}
          </Field>
          <Button type="submit" pending={pending}>
            Validar código
          </Button>
        </form>
        <ErrorNotice error={error} />
        {outcome && (
          <Notice
            tone={outcome.accepted ? "success" : "error"}
            title={outcome.accepted ? "Código aceptado" : "Código rechazado"}
          >
            <p data-testid="outcome">{outcome.message}</p>
            <p className="text-sm">
              {outcome.source}. Resultado simulado, no autorizado por Visa.
            </p>
          </Notice>
        )}
      </div>

      <section aria-labelledby="casos">
        <h2 id="casos">Probar un caso</h2>
        <p className="mt-1 mb-4 text-slate">
          Cada caso prepara lo necesario con la tarjeta elegida y envía la validación. Reemplaza el
          código vigente de esa tarjeta.
        </p>
        <ul className="divide-y divide-line rounded-lg border border-line bg-white">
          {SCENARIOS.map((scenario) => (
            <li key={scenario.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <p className="font-medium">{scenario.label}</p>
                <p className="text-sm text-slate">{scenario.steps}</p>
              </div>
              <Button
                variant="secondary"
                aria-label={`Probar: ${scenario.label}`}
                disabled={pending || card.status !== "active"}
                onClick={() => execute(scenario.label, () => scenario.run(cardId))}
              >
                Probar
              </Button>
            </li>
          ))}
        </ul>
        {card.status !== "active" && (
          <p className="mt-3 text-slate">Los casos requieren una tarjeta activa.</p>
        )}
      </section>
    </div>
  );
}

export default function ValidationPage() {
  const { data: cards, error, reload } = useResource<Card[]>("/cards");
  return (
    <>
      <PageHeader title="Validación">
        Compruebe un código simulado. Si es correcto, queda consumido.
      </PageHeader>
      {error ? (
        <ErrorNotice error={error} onRetry={reload} />
      ) : !cards ? (
        <Loading />
      ) : cards.length === 0 ? (
        <NoCards />
      ) : (
        <Suspense fallback={<Loading />}>
          <Validator cards={cards} />
        </Suspense>
      )}
    </>
  );
}
