"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthFrame } from "@/components/AuthFrame";
import { Button, ErrorNotice, Field } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { api, ApiError } from "@/services/api";

export default function LoginPage() {
  const router = useRouter();
  const [identity, setIdentity] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [needsOtp, setNeedsOtp] = useState(false);
  const { pending, error, run } = useAction();

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      try {
        await api("POST", "/auth/login", { identity, password, ...(needsOtp && { otp }) });
        router.replace("/dashboard");
      } catch (cause) {
        if (cause instanceof ApiError && cause.code === "mfa_required") {
          setNeedsOtp(true);
          return;
        }
        throw cause;
      }
    });
  }

  return (
    <AuthFrame title="Iniciar sesión">
      <form method="post" onSubmit={submit} className="space-y-4">
        <Field label="Usuario o correo">
          {(props) => (
            <input
              {...props}
              className="control"
              autoComplete="username"
              required
              minLength={3}
              value={identity}
              onChange={(e) => setIdentity(e.target.value)}
            />
          )}
        </Field>
        <Field label="Contraseña">
          {(props) => (
            <input
              {...props}
              type="password"
              className="control"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          )}
        </Field>
        {needsOtp && (
          <Field label="Código de verificación" hint="Los 6 dígitos de su aplicación TOTP.">
            {(props) => (
              <input
                {...props}
                autoFocus
                className="control tabular-nums"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                maxLength={6}
                required
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
              />
            )}
          </Field>
        )}
        <ErrorNotice error={error} />
        <Button type="submit" pending={pending} className="w-full">
          Iniciar sesión
        </Button>
      </form>
      <p>
        ¿No tiene cuenta?{" "}
        <Link href="/register" className="font-semibold text-green underline">
          Crear cuenta
        </Link>
      </p>
    </AuthFrame>
  );
}
