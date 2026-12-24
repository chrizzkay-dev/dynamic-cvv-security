"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AuthFrame } from "@/components/AuthFrame";
import { Button, ErrorNotice, Field } from "@/components/ui";
import { useAction } from "@/hooks/useAction";
import { api } from "@/services/api";

export default function RegisterPage() {
  const router = useRouter();
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const { pending, error, run } = useAction();
  const set = (name: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm({ ...form, [name]: e.target.value });

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await api("POST", "/auth/register", form);
      await api("POST", "/auth/login", { identity: form.username, password: form.password });
      router.replace("/dashboard");
    });
  }

  return (
    <AuthFrame title="Crear cuenta">
      <form method="post" onSubmit={submit} className="space-y-4">
        <Field label="Usuario" hint="De 3 a 40 letras, números, puntos o guiones.">
          {(props) => (
            <input
              {...props}
              className="control"
              autoComplete="username"
              pattern="[a-zA-Z0-9_.\-]{3,40}"
              required
              value={form.username}
              onChange={set("username")}
            />
          )}
        </Field>
        <Field label="Correo">
          {(props) => (
            <input
              {...props}
              type="email"
              className="control"
              autoComplete="email"
              required
              value={form.email}
              onChange={set("email")}
            />
          )}
        </Field>
        <Field label="Contraseña" hint="Al menos 12 caracteres. No use la de su banco.">
          {(props) => (
            <input
              {...props}
              type="password"
              className="control"
              autoComplete="new-password"
              minLength={12}
              maxLength={128}
              required
              value={form.password}
              onChange={set("password")}
            />
          )}
        </Field>
        <ErrorNotice error={error} />
        <Button type="submit" pending={pending} className="w-full">
          Crear cuenta
        </Button>
      </form>
      <p>
        ¿Ya tiene cuenta?{" "}
        <Link href="/login" className="font-semibold text-green underline">
          Iniciar sesión
        </Link>
      </p>
    </AuthFrame>
  );
}
