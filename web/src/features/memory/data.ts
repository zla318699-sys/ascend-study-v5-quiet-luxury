import { queryOptions } from "@tanstack/react-query";
import { api, ok } from "@/api/client";

export const mindmapQuery = (subject_id: string) =>
  queryOptions({
    queryKey: ["mindmap", subject_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/memory/mindmap", { signal, params: { query: { subject_id } } })),
    enabled: Boolean(subject_id),
  });

export const scheduleQuery = (concept_id: string) =>
  queryOptions({
    queryKey: ["memory", "concept", concept_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/memory/concepts/{concept_id}", { signal, params: { path: { concept_id } } })),
    enabled: Boolean(concept_id),
  });

export const reviewQuery = (item_id: string) =>
  queryOptions({
    queryKey: ["memory", "review", item_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/memory/reviews/{item_id}", { signal, params: { path: { item_id } } })),
    enabled: Boolean(item_id),
    staleTime: Infinity,
  });

export const palaceQuery = queryOptions({ queryKey: ["palace"], queryFn: ({ signal }) => ok(api.GET("/api/v1/memory/palace", { signal })) });
