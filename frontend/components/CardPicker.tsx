import Link from "next/link";

import { Empty, Field } from "@/components/ui";
import type { Card } from "@/types/api";

export function CardPicker({
  cards,
  value,
  onChange,
  disabled,
}: {
  cards: Card[];
  value: string;
  onChange: (id: string) => void;
  disabled?: boolean;
}) {
  return (
    <Field label="Tarjeta ficticia">
      {(props) => (
        <select
          {...props}
          className="control"
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
        >
          {cards.map((card) => (
            <option key={card.id} value={card.id}>
              {card.alias}
              {card.status === "disabled" ? " (desactivada)" : ""}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}

export function NoCards() {
  return (
    <Empty title="Todavía no tiene tarjetas ficticias">
      <Link href="/cards" className="font-semibold text-green underline">
        Crear una tarjeta
      </Link>
    </Empty>
  );
}
