"use client";

import { CircleCheck, CircleX, Info, LoaderCircle } from "lucide-react";
import { useEffect, useId, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";

import type { ApiError } from "@/services/api";

const VARIANTS = {
  primary: "bg-green text-white hover:bg-[#145f45]",
  secondary: "border border-slate/60 bg-white text-navy hover:bg-mist",
  danger: "border border-red/50 bg-white text-red hover:bg-red-pale",
};

export function Button({
  variant = "primary",
  pending = false,
  children,
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof VARIANTS;
  pending?: boolean;
}) {
  return (
    <button
      type="button"
      {...props}
      disabled={props.disabled || pending}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 py-2 font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-55 ${VARIANTS[variant]} ${className}`}
    >
      {pending && <LoaderCircle aria-hidden className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: (props: { id: string; "aria-describedby"?: string }) => ReactNode;
}) {
  const id = useId();
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block font-medium">
        {label}
      </label>
      {children({ id, "aria-describedby": hint ? `${id}-hint` : undefined })}
      {hint && (
        <p id={`${id}-hint`} className="text-sm text-slate">
          {hint}
        </p>
      )}
    </div>
  );
}

const TONES = {
  success: { box: "border-green/40 bg-green-pale text-[#0f543c]", Icon: CircleCheck },
  error: { box: "border-red/40 bg-red-pale text-red", Icon: CircleX },
  info: { box: "border-line bg-mist text-navy", Icon: Info },
};

export function Notice({
  tone = "info",
  title,
  children,
}: {
  tone?: keyof typeof TONES;
  title?: string;
  children?: ReactNode;
}) {
  const { box, Icon } = TONES[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`flex gap-3 rounded-md border p-4 ${box}`}
    >
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0" />
      <div className="min-w-0 space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        {children}
      </div>
    </div>
  );
}

export function ErrorNotice({ error, onRetry }: { error?: ApiError; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <Notice tone="error">
      <p>{error.message}</p>
      {error.requestId && error.status >= 500 && (
        <p className="text-sm break-all">Identificador de solicitud: {error.requestId}</p>
      )}
      {onRetry && (
        <button type="button" className="font-semibold underline" onClick={onRetry}>
          Reintentar
        </button>
      )}
    </Notice>
  );
}

export function Loading({ label = "Cargando" }: { label?: string }) {
  return (
    <p role="status" className="flex items-center gap-2 py-6 text-slate">
      <LoaderCircle aria-hidden className="size-5 animate-spin" />
      {label}…
    </p>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="space-y-2 rounded-lg border border-dashed border-slate/50 p-8 text-center">
      <p className="font-semibold">{title}</p>
      <div className="text-slate">{children}</div>
    </div>
  );
}

const PILLS = {
  good: "bg-green-pale text-[#0f543c]",
  bad: "bg-red-pale text-red",
  warn: "bg-amber-pale text-amber",
  neutral: "bg-mist text-slate",
};

export function Pill({ tone, children }: { tone: keyof typeof PILLS; children: ReactNode }) {
  return (
    <span className={`inline-block rounded px-2 py-0.5 text-sm font-semibold whitespace-nowrap ${PILLS[tone]}`}>
      {children}
    </span>
  );
}

export function PageHeader({
  title,
  children,
  action,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="max-w-2xl space-y-1.5">
        <h1>{title}</h1>
        {children && <p className="text-slate">{children}</p>}
      </div>
      {action}
    </header>
  );
}

/** Diálogo nativo: gestiona foco, Escape y bloqueo del fondo. */
export function Dialog({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      className="m-auto w-[min(30rem,calc(100vw-2rem))] rounded-lg p-6 text-navy backdrop:bg-navy-deep/60"
    >
      <h2 id={titleId} className="mb-4">
        {title}
      </h2>
      {children}
    </dialog>
  );
}
