import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { Navigate, useNavigate } from "react-router";
import { api, forgetToken, ok } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { sessionQuery } from "@/api/session";
import { homeOf } from "@/app/paths";
import { useSignOut } from "@/app/shell/Shell";
import { Button } from "@/ds/button";
import { cx } from "@/ds/cx";
import { Loaded } from "@/ds/layout";
import { Doorway } from "./Doorway";

export function Component() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const session = useQuery(sessionQuery);
  const signOut = useSignOut();
  const choose = useAction((membership_id: string) => ok(api.POST("/api/v1/auth/membership", { body: { membership_id } })), {
    keep: true,
    then: (_, membership_id) => {
      const role = session.data?.memberships.find((item) => item.membership_id === membership_id)?.role ?? "student";
      // Nothing of the previous workspace may survive the switch.
      forgetToken();
      queries.clear();
      void navigate(homeOf(role), { replace: true });
    },
  });
  if (session.data === null) return <Navigate to="/login" replace />;
  return (
    <Doorway title={t("auth.workspaces.title")} line={t("auth.workspaces.body")}>
      <Loaded query={session}>
        {(data) => (
          <>
            <ul className="grid gap-3">
              {data?.memberships.map((item) => {
                const current = item.membership_id === data.active_membership_id;
                return (
                  <li key={item.membership_id}>
                    <button
                      type="button"
                      disabled={choose.isPending}
                      onClick={() => choose.mutate(item.membership_id)}
                      className={cx("paper flex min-h-18 w-full items-center justify-between gap-4 rounded-card px-5 py-3 text-start hover:shadow-lift", current && "border-accent")}
                    >
                      <span>
                        <span className="block font-semibold"><bdi>{item.tenant_name}</bdi></span>
                        <span className="text-sm text-muted">{t(`common.role.${item.role}`)}</span>
                      </span>
                      {current ? <span className="text-sm text-accent-ink">{t("auth.workspaces.current")}</span> : null}
                    </button>
                  </li>
                );
              })}
            </ul>
            {data?.memberships.length === 0 ? <p>{t("auth.workspaces.none")}</p> : null}
            <Button tone="plain" className="mt-6" onClick={() => signOut.mutate()}>{t("shell.user.signOut")}</Button>
          </>
        )}
      </Loaded>
    </Doorway>
  );
}
