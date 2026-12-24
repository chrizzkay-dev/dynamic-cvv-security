import { Pill } from "@/components/ui";
import type { Provider } from "@/types/api";

const STATUS: Record<Provider["status"], [string, "good" | "warn" | "neutral" | "bad"]> = {
  active: ["Activo", "good"],
  mock: ["Ficticio", "warn"],
  ready: ["Configurado", "good"],
  misconfigured: ["Configuración incompleta", "bad"],
  disabled: ["Desactivado", "neutral"],
  reserved: ["Reservado", "neutral"],
};

export function ProviderList({ providers }: { providers: Provider[] }) {
  return (
    <ul className="divide-y divide-line">
      {providers.map((provider) => {
        const [label, tone] = STATUS[provider.status];
        return (
          <li key={provider.name} className="py-3 first:pt-0 last:pb-0">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-medium">{provider.label}</p>
              <Pill tone={tone}>{label}</Pill>
            </div>
            <p className="mt-1 text-sm text-slate">{provider.detail}</p>
          </li>
        );
      })}
    </ul>
  );
}
