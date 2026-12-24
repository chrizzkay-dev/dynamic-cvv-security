import { formatRemaining } from "@/services/labels";

/** Reverso de una tarjeta ficticia: el panel de firma se consume con el tiempo. */
export function CardBack({
  alias,
  identifier,
  code,
  remaining,
  total,
  active,
}: {
  alias: string;
  identifier: string;
  code?: string;
  remaining: number;
  total: number;
  active: boolean;
}) {
  const ratio = active && total > 0 ? remaining / total : 0;
  const low = ratio < 0.15;
  return (
    <div className="w-full max-w-md overflow-hidden rounded-2xl bg-navy pb-5 text-white">
      <div aria-hidden className="mt-6 h-11 bg-navy-deep" />
      <div className="px-5 pt-5">
        <div className="signature relative flex h-20 items-center justify-between overflow-hidden rounded-md pl-4 text-navy">
          <span className="rounded bg-white/85 px-1.5 text-sm font-bold text-amber">SIMULADO</span>
          <span className="flex h-full min-w-32 items-center justify-center bg-white px-4">
            {code ? (
              <output
                aria-label="Código simulado"
                data-testid="simulated-code"
                className={`text-4xl font-bold tracking-[0.18em] tabular-nums [font-stretch:120%] ${
                  active ? "" : "text-slate line-through"
                }`}
              >
                {code}
              </output>
            ) : (
              <span className="text-slate">Sin código</span>
            )}
          </span>
          <span
            aria-hidden
            data-testid="time-strip"
            className={`absolute bottom-0 left-0 h-1.5 w-full origin-left ${low ? "bg-amber" : "bg-green"}`}
            style={{ transform: `scaleX(${ratio})` }}
          />
        </div>
        <div className="mt-4 flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
          <div className="min-w-0">
            <p className="truncate font-semibold">{alias}</p>
            <p className="text-sm text-white/75">{identifier}</p>
          </div>
          <p className="text-right">
            <span className="block text-sm text-white/75">Tiempo restante</span>
            <span role="timer" className="text-xl font-semibold tabular-nums">
              {active ? formatRemaining(remaining) : "00:00:00"}
            </span>
          </p>
        </div>
      </div>
    </div>
  );
}
