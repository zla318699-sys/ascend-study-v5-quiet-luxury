import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useLocation, useNavigate, useSearchParams } from "react-router";
import { api, ApiError, forgetToken, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { sessionQuery } from "@/api/session";
import { Button, Go } from "@/ds/button";
import { Field, Input, PasswordInput } from "@/ds/field";
import { Notice, useErrorText } from "@/ds/layout";
import { Doorway } from "./Doorway";

export function Component() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const errorText = useErrorText();
  const [params] = useSearchParams();
  const { state } = useLocation() as { state: { from?: string } | null };
  const session = useQuery(sessionQuery);
  const [form, setForm] = useState<Schemas["Login"]>({ identifier: "", password: "" });
  const enter = useAction((body: Schemas["Login"]) => ok(api.POST("/api/v1/auth/login", { body })), {
    quiet: true,
    keep: true,
    then: () => {
      forgetToken();
      queries.clear();
      void navigate(state?.from ?? "/", { replace: true });
    },
    failed: () => setForm((before) => ({ ...before, password: "" })),
  });
  if (session.data) return <Navigate to={state?.from ?? "/"} replace />;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (form.identifier.trim() && form.password) enter.mutate({ ...form, identifier: form.identifier.trim() });
  };
  const problem = enter.error;
  const wrong = problem instanceof ApiError && (problem.status === 401 || problem.status === 422);
  const reason = params.get("reason");
  return (
    <Doorway title={t("auth.title")} line={t("auth.line")}>
      <form onSubmit={submit} className="grid gap-5" noValidate>
        {problem ? (
          <div role="alert"><Notice tone="bad">{wrong ? t("auth.wrong") : errorText(problem)}</Notice></div>
        ) : reason === "expired" ? (
          <Notice>{t("auth.expired")}</Notice>
        ) : reason === "out" ? (
          <Notice tone="good">{t("auth.signedOut")}</Notice>
        ) : null}
        <Field label={t("auth.identifier")}>
          <Input
            name="identifier" dir="ltr" autoComplete="username" autoCapitalize="none" spellCheck={false} required maxLength={254}
            value={form.identifier} onChange={(event) => setForm({ ...form, identifier: event.target.value })}
            className="rtl:text-right"
          />
        </Field>
        <Field label={t("auth.password")}>
          <PasswordInput
            name="password" autoComplete="current-password" required maxLength={256}
            value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })}
          />
        </Field>
        <Button type="submit" tone="primary" size="lg" busy={enter.isPending} disabled={!form.identifier.trim() || !form.password}>
          {enter.isPending ? t("auth.busy") : t("auth.submit")}
        </Button>
        <p className="text-sm text-muted">{t("auth.help")}</p>
        <p className="text-sm"><Go to="/install" className="text-action-ink underline underline-offset-4">{t("auth.install.title")}</Go></p>
      </form>
    </Doorway>
  );
}
