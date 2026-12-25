import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { api, ok, type Schemas } from "@/api/client";
import { queries, useAction } from "@/api/query";
import { settingsQuery } from "@/api/session";
import { lookOf, setLook, type Look } from "@/app/appearance";
import { setLocale } from "@/i18n";

/** The account's saved look wins over whatever this device remembered from someone else. */
export function useSettingsSync(): void {
  const { data } = useQuery(settingsQuery);
  useEffect(() => {
    if (!data) return;
    const look = lookOf(data);
    setLook(look);
    if (look.locale && document.documentElement.lang !== look.locale) void setLocale(look.locale);
  }, [data]);
}

/** Applies a change at once, then keeps it with the account. */
export function useSaveLook(): (patch: Partial<Look>) => void {
  const { data } = useQuery(settingsQuery);
  const save = useAction((body: Schemas["UserSettings"]) => ok(api.PUT("/api/v1/settings", { body })), {
    keep: true,
    then: (settings) => queries.setQueryData(settingsQuery.queryKey, settings),
  });
  return (patch) => {
    setLook(patch);
    if (patch.locale) void setLocale(patch.locale);
    if (data) save.mutate({ ...data, ...patch });
  };
}
