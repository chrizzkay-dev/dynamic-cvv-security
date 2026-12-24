import type { UsageStats } from "@/types/api";

const STATS: [keyof UsageStats, string][] = [
  ["total_cards", "Tarjetas ficticias"],
  ["codes_generated", "Códigos generados"],
  ["codes_active", "Códigos vigentes"],
  ["codes_accepted", "Validaciones correctas"],
  ["codes_expired", "Códigos vencidos"],
  ["validations_rejected", "Validaciones rechazadas"],
];

export function StatStrip({ stats }: { stats: UsageStats }) {
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-line bg-line sm:grid-cols-3 xl:grid-cols-6">
      {STATS.map(([key, label]) => (
        <div key={key} className="flex flex-col-reverse justify-end bg-white p-4">
          <dt className="text-sm leading-snug text-slate">{label}</dt>
          <dd data-testid={key} className="text-3xl font-semibold tabular-nums">
            {stats[key]}
          </dd>
        </div>
      ))}
    </dl>
  );
}
