import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useNavigate } from "react-router";
import { api, ApiError, forgetToken, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { sessionQuery } from "@/api/session";
import { Button } from "@/ds/button";
import { Field, PasswordInput } from "@/ds/field";
import { useErrorText } from "@/ds/layout";
import { toast } from "@/ds/toast";
import { Doorway } from "./Doorway";

const SHORTEST = 12;

export function Component() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const text = useErrorText();
  const session = useQuery(sessionQuery);
  const [form, setForm] = useState({ current: "", next: "", again: "" });
  const [tried, setTried] = useState(false);
  const save = useAction((body: Schemas["PasswordChange"]) => ok(api.POST("/api/v1/auth/password", { body })), {
    quiet: true,
    keep: true,
    then: () => {
      forgetToken();
      queries.clear();
      toast.show(t("auth.change.done"));
      void navigate("/", { replace: true });
    },
  });
  if (session.data === null) return <Navigate to="/login" replace />;
  const must = session.data?.must_change_password ?? false;
  const short = tried && form.next.length < SHORTEST ? t("auth.change.short") : undefined;
  const mismatch = tried && form.again !== form.next ? t("auth.change.mismatch") : undefined;
  const code = save.error instanceof ApiError ? save.error.code : null;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setTried(true);
    if (form.next.length >= SHORTEST && form.next === form.again) save.mutate({ current_password: form.current, new_password: form.next });
  };
  const field = (name: keyof typeof form, complete: string) => ({
    value: form[name],
    autoComplete: complete,
    maxLength: 256,
    required: true,
    onChange: (event: { target: { value: string } }) => setForm({ ...form, [name]: event.target.value }),
  });
  return (
    <Doorway title={t("auth.change.title")} {...(must && { line: t("auth.change.must") })}>
      <form onSubmit={submit} noValidate className="grid gap-5">
        <Field label={t("auth.change.current")} error={code === "invalid_credentials" ? t("auth.change.wrong") : undefined}>
          <PasswordInput {...field("current", "current-password")} />
        </Field>
        <Field label={t("auth.change.next")} hint={t("auth.change.rule")} error={short ?? (code === "weak_password" ? t("auth.change.weak") : undefined)}>
          <PasswordInput {...field("next", "new-password")} />
        </Field>
        <Field label={t("auth.change.again")} error={mismatch}>
          <PasswordInput {...field("again", "new-password")} />
        </Field>
        {save.error && code !== "invalid_credentials" && code !== "weak_password" ? <p role="alert" className="text-sm text-bad">{text(save.error)}</p> : null}
        <div className="flex gap-3">
          <Button type="submit" tone="primary" busy={save.isPending} disabled={!form.current || !form.next}>{t("auth.change.submit")}</Button>
          {must ? null : <Button onClick={() => void navigate(-1)}>{t("common.do.cancel")}</Button>}
        </div>
      </form>
    </Doorway>
  );
}
