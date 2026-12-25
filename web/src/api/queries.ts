import { infiniteQueryOptions, keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, ok, type Schemas } from "./client";

/** Reads used by more than one screen. The key's first word is the subject of the read. */
export const homeQuery = queryOptions({ queryKey: ["home"], queryFn: ({ signal }) => ok(api.GET("/api/v1/home", { signal })) });

export const subjectsQuery = queryOptions({
  queryKey: ["subjects"],
  queryFn: ({ signal }) => ok(api.GET("/api/v1/subjects", { signal })),
  staleTime: 5 * 60_000,
});

export const subjectQuery = (subject_id: string) =>
  queryOptions({
    queryKey: ["subjects", subject_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/subjects/{subject_id}", { signal, params: { path: { subject_id } } })),
    enabled: Boolean(subject_id),
  });

export const conceptQuery = (concept_id: string) =>
  queryOptions({
    queryKey: ["concepts", concept_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/concepts/{concept_id}", { signal, params: { path: { concept_id } } })),
    enabled: Boolean(concept_id),
  });

export const universeQuery = queryOptions({ queryKey: ["universe"], queryFn: ({ signal }) => ok(api.GET("/api/v1/universe", { signal })) });

export const currentSessionQuery = queryOptions({
  queryKey: ["sessions", "current"],
  queryFn: ({ signal }) => ok(api.GET("/api/v1/sessions/current", { signal })),
});

export const sessionsQuery = queryOptions({
  queryKey: ["sessions", "history"],
  queryFn: ({ signal }) => ok(api.GET("/api/v1/sessions", { signal, params: { query: { limit: 20 } } })),
});

export const libraryQuery = (filter: { subject_id?: string; kind?: Schemas["DocumentView"]["kind"] } = {}) =>
  queryOptions({
    queryKey: ["library", filter],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/library", { signal, params: { query: filter } })),
    placeholderData: keepPreviousData,
  });

export const documentQuery = (document_id: string) =>
  queryOptions({
    queryKey: ["library", document_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/library/{document_id}", { signal, params: { path: { document_id } } })),
    enabled: Boolean(document_id),
  });

export const memoryQuery = queryOptions({ queryKey: ["memory"], queryFn: ({ signal }) => ok(api.GET("/api/v1/memory", { signal })) });

export const mistakesQuery = (filter: { subject_id?: string; include_resolved?: boolean } = {}) =>
  queryOptions({
    queryKey: ["mistakes", filter],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/mistakes", { signal, params: { query: filter } })),
    placeholderData: keepPreviousData,
  });

export const cortexQuery = queryOptions({ queryKey: ["cortex"], queryFn: ({ signal }) => ok(api.GET("/api/v1/cortex", { signal })) });

export const examsQuery = (subject_id?: string) =>
  queryOptions({
    queryKey: ["exams", subject_id ?? "all"],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/exams", { signal, params: { query: subject_id ? { subject_id } : {} } })),
    placeholderData: keepPreviousData,
  });

export const attemptsQuery = queryOptions({ queryKey: ["attempts"], queryFn: ({ signal }) => ok(api.GET("/api/v1/exams/attempts", { signal })) });

export const achievementsQuery = queryOptions({ queryKey: ["achievements"], queryFn: ({ signal }) => ok(api.GET("/api/v1/achievements", { signal })) });

export const labsQuery = queryOptions({ queryKey: ["labs"], queryFn: ({ signal }) => ok(api.GET("/api/v1/labs", { signal })) });

export const missionsQuery = queryOptions({ queryKey: ["missions"], queryFn: ({ signal }) => ok(api.GET("/api/v1/missions", { signal })) });

export const studiesQuery = queryOptions({ queryKey: ["studies"], queryFn: ({ signal }) => ok(api.GET("/api/v1/my/studies", { signal })) });

export const examDatesQuery = queryOptions({ queryKey: ["exam-dates"], queryFn: ({ signal }) => ok(api.GET("/api/v1/exam-dates", { signal })) });

export const notesQuery = (filter: { subject_id?: string; concept_id?: string; document_id?: string } = {}) =>
  infiniteQueryOptions({
    queryKey: ["notes", filter],
    initialPageParam: null as string | null,
    queryFn: ({ signal, pageParam }) =>
      ok(api.GET("/api/v1/notes", { signal, params: { query: { ...filter, limit: 20, ...(pageParam && { cursor: pageParam }) } } })),
    getNextPageParam: (page) => page.next_cursor,
  });

export const classesQuery = queryOptions({ queryKey: ["studio", "classes"], queryFn: ({ signal }) => ok(api.GET("/api/v1/studio/classes", { signal })) });
