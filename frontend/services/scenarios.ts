import { api, ApiError } from "@/services/api";
import type { GeneratedCode, ValidationResponse } from "@/types/api";

export interface Outcome {
  accepted: boolean;
  result: string;
  message: string;
}

/** Valida y convierte una solicitud mal formada (422) en un resultado visible. */
export async function validate(cardId: string, code: string): Promise<Outcome> {
  try {
    return await api<ValidationResponse>("POST", "/cvv/validate", { card_id: cardId, code });
  } catch (error) {
    if (error instanceof ApiError && error.code === "invalid_request") {
      return {
        accepted: false,
        result: "invalid_request",
        message: "La solicitud no es válida: el código debe tener exactamente 3 dígitos.",
      };
    }
    throw error;
  }
}

const generate = (cardId: string) =>
  api<GeneratedCode>("POST", "/cvv/generate", { card_id: cardId, ttl_hours: 1 });

export const SCENARIOS: {
  id: string;
  label: string;
  steps: string;
  run: (cardId: string) => Promise<Outcome>;
}[] = [
  {
    id: "valid",
    label: "Código válido",
    steps: "Genera un código y lo valida.",
    run: async (card) => validate(card, (await generate(card)).code),
  },
  {
    id: "incorrect",
    label: "Código incorrecto",
    steps: "Genera un código y envía otro distinto.",
    run: async (card) => {
      const { code } = await generate(card);
      return validate(card, String((Number(code) + 1) % 1000).padStart(3, "0"));
    },
  },
  {
    id: "expired",
    label: "Código vencido",
    steps: "Genera un código, fuerza su vencimiento y lo envía.",
    run: async (card) => {
      const { id, code } = await generate(card);
      await api("POST", "/cvv/expire", { code_id: id });
      return validate(card, code);
    },
  },
  {
    id: "used",
    label: "Código ya utilizado",
    steps: "Valida un código y vuelve a enviarlo.",
    run: async (card) => {
      const { code } = await generate(card);
      await validate(card, code);
      return validate(card, code);
    },
  },
  {
    id: "disabled",
    label: "Tarjeta desactivada",
    steps: "Desactiva la tarjeta, envía el código y la reactiva.",
    run: async (card) => {
      const { code } = await generate(card);
      await api("PATCH", `/cards/${card}`, { status: "disabled" });
      try {
        return await validate(card, code);
      } finally {
        await api("PATCH", `/cards/${card}`, { status: "active" });
      }
    },
  },
  {
    id: "invalid",
    label: "Solicitud inválida",
    steps: "Envía un código con formato incorrecto.",
    run: (card) => validate(card, "12A"),
  },
];
