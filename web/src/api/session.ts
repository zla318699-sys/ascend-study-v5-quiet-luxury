import { queryOptions, useSuspenseQuery } from "@tanstack/react-query";
import { api, ApiError, ok, type Schemas } from "./client";

export type Role = Schemas["MembershipView"]["role"];

export const sessionQuery = queryOptions({
  queryKey: ["session"],
  queryFn: async ({ signal }): Promise<Schemas["SessionView"] | null> => {
    try {
      return await ok(api.GET("/api/v1/auth/session", { signal }));
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  },
  staleTime: 5 * 60_000,
});

export const settingsQuery = queryOptions({
  queryKey: ["settings"],
  queryFn: ({ signal }) => ok(api.GET("/api/v1/settings", { signal })),
  staleTime: 5 * 60_000,
});

/** Inside the shell there is always a session with a chosen workspace: the route guard has seen to it. */
export function useMe(): { name: string; role: Role; tenant: string; membershipId: string; many: boolean } {
  const { data } = useSuspenseQuery(sessionQuery);
  const active = data?.memberships.find((item) => item.membership_id === data.active_membership_id);
  return {
    name: data?.display_name ?? "",
    role: active?.role ?? "student",
    tenant: active?.tenant_name ?? "",
    membershipId: active?.membership_id ?? "",
    many: (data?.memberships.length ?? 0) > 1,
  };
}
