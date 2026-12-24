"use client";

import { useState, type FormEvent } from "react";

import { Button, ErrorNotice, Field, Notice, PageHeader, Pill } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";

function PasswordInput({
  label,
  value,
  onChange,
  isNew = false,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  isNew?: boolean;
}) {
  return (
    <Field label={label} hint={isNew ? "Al menos 12 caracteres." : undefined}>
      {(props) => (
        <input
          {...props}
          type="password"
          className="control"
          autoComplete={isNew ? "new-password" : "current-password"}
          minLength={isNew ? 12 : 1}
          maxLength={128}
          required
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </Field>
  );
}

function OtpInput({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return (
    <Field label="Código de verificación" hint="Los 6 dígitos de su aplicación TOTP.">
      {(props) => (
        <input
          {...props}
          className="control tabular-nums"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]{6}"
          maxLength={6}
          required
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </Field>
  );
}

function PasswordPanel() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [saved, setSaved] = useState(false);
  const { pending, error, run } = useAction();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    const body = { current_password: current, new_password: next };
    if (await run(() => api("POST", "/auth/password", body))) {
      setCurrent("");
      setNext("");
      setSaved(true);
    }
  }

  return (
    <form onSubmit={submit} className="panel space-y-4">
      <h2>Contraseña</h2>
      <PasswordInput label="Contraseña actual" value={current} onChange={setCurrent} />
      <PasswordInput label="Contraseña nueva" value={next} onChange={setNext} isNew />
      <ErrorNotice error={error} />
      {saved && (
        <Notice tone="success">Contraseña cambiada. Se cerraron las demás sesiones.</Notice>
      )}
      <Button type="submit" pending={pending}>
        Cambiar contraseña
      </Button>
    </form>
  );
}

function MfaPanel() {
  const { user, reload } = useSession();
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [secret, setSecret] = useState<string>();
  const { pending, error, run } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      if (user.mfa_enabled) {
        await api("POST", "/auth/mfa/disable", { password, otp });
      } else if (!secret) {
        const setup = await api<{ secret: string }>("POST", "/auth/mfa/setup", { password });
        setSecret(setup.secret);
        setPassword("");
        return;
      } else {
        await api("POST", "/auth/mfa/enable", { otp });
        setSecret(undefined);
      }
      setPassword("");
      setOtp("");
      await reload();
    });
  }

  return (
    <form onSubmit={submit} className="panel space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2>Verificación en dos pasos</h2>
        <Pill tone={user.mfa_enabled ? "good" : "warn"}>
          {user.mfa_enabled ? "Activa" : "Inactiva"}
        </Pill>
      </div>
      <p className="text-slate">
        Pide un código temporal de una aplicación TOTP al iniciar sesión.
      </p>
      {secret && !user.mfa_enabled && (
        <div className="space-y-2">
          <p>Añada esta clave a su aplicación (tipo: basada en tiempo) y escriba el código.</p>
          <p data-testid="totp-secret" className="signature rounded-md border border-line p-3 text-lg font-semibold break-all">
            {secret}
          </p>
          <p className="text-sm text-slate">
            Se muestra una sola vez. Sin ella ni la aplicación no podrá entrar en la cuenta.
          </p>
        </div>
      )}
      {(user.mfa_enabled || !secret) && (
        <PasswordInput label="Confirme su contraseña" value={password} onChange={setPassword} />
      )}
      {(user.mfa_enabled || secret) && <OtpInput value={otp} onChange={setOtp} />}
      <ErrorNotice error={error} />
      <Button type="submit" variant={user.mfa_enabled ? "danger" : "primary"} pending={pending}>
        {user.mfa_enabled ? "Desactivar" : secret ? "Activar" : "Configurar"}
      </Button>
    </form>
  );
}

export default function SecurityPage() {
  return (
    <>
      <PageHeader title="Seguridad">Proteja el acceso a su cuenta.</PageHeader>
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        <MfaPanel />
        <PasswordPanel />
      </div>
    </>
  );
}
