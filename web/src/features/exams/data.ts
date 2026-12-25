import { queryOptions } from "@tanstack/react-query";
import { api, ok } from "@/api/client";

export const attemptQuery = (attempt_id: string) =>
  queryOptions({
    queryKey: ["attempt", attempt_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/exams/attempts/{attempt_id}", { signal, params: { path: { attempt_id } } })),
    staleTime: Infinity,
    gcTime: 0,
  });

export const resultQuery = (attempt_id: string) =>
  queryOptions({
    queryKey: ["result", attempt_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/exams/attempts/{attempt_id}/result", { signal, params: { path: { attempt_id } } })),
  });

export const frequencyQuery = (subject_id: string) =>
  queryOptions({
    queryKey: ["frequency", subject_id],
    queryFn: ({ signal }) => ok(api.GET("/api/v1/exams/frequency", { signal, params: { query: { subject_id } } })),
    enabled: Boolean(subject_id),
  });
