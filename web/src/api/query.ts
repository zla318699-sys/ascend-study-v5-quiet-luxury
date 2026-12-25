import { MutationCache, QueryCache, QueryClient, useMutation, type UseMutationResult } from "@tanstack/react-query";
import { ApiError } from "./client";
import { toast } from "@/ds/toast";

declare module "@tanstack/react-query" {
  interface Register {
    defaultError: Error;
    mutationMeta: { quiet?: boolean; keep?: boolean };
  }
}

const isRefusal = (error: Error) => error instanceof ApiError && error.status >= 400 && error.status < 500;
let onExpired: () => void = () => undefined;

/** Called once by the router: a 401 anywhere means the session ended. */
export function whenExpired(handler: () => void): void {
  onExpired = handler;
}

function watch(error: Error): void {
  if (error instanceof ApiError && error.code === "unauthenticated") onExpired();
}

export const queries: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError: watch }),
  mutationCache: new MutationCache({
    onError: (error, _input, _context, mutation) => {
      watch(error);
      if (!mutation.meta?.quiet) toast.error(error);
    },
    // Learning touches almost everything (world, plan, reviews, advice). Mark all of it stale; only what is on
    // screen is fetched again.
    onSuccess: (_data, _input, _context, mutation) => {
      if (!mutation.meta?.keep) void queries.invalidateQueries();
    },
  }),
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 5 * 60_000,
      retry: (count, error) => !isRefusal(error) && count < 2,
      refetchOnWindowFocus: false,
    },
    mutations: { retry: false, networkMode: "always" },
  },
});

interface ActionOptions<Input, Output> {
  /** What to tell the learner when it worked. */
  done?: string | ((output: Output, input: Input) => string | null);
  then?: (output: Output, input: Input) => void;
  failed?: (error: Error, input: Input) => void;
  /** The screen shows the error itself, next to the field it concerns. */
  quiet?: boolean;
  /** Leave the cached screens alone. */
  keep?: boolean;
}

export type Action<Input, Output> = UseMutationResult<Output, Error, Input>;

export function useAction<Input = void, Output = unknown>(
  run: (input: Input) => Promise<Output>,
  { done, then, failed, quiet = false, keep = false }: ActionOptions<Input, Output> = {},
): Action<Input, Output> {
  return useMutation({
    mutationFn: run,
    meta: { quiet, keep },
    onSuccess: (output, input) => {
      const message = typeof done === "function" ? done(output, input) : done;
      if (message) toast.show(message);
      then?.(output, input);
    },
    onError: (error, input) => failed?.(error, input),
  });
}
