import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "./api";

/** Minimal replacement for a query library: fetch-on-mount + manual refetch. */
export function useApiGet<T>(fn: () => Promise<T>, deps: any[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    fnRef.current()
      .then(setData)
      .catch((e) => setError(e instanceof ApiError ? e : new ApiError(500, { detail: "Unknown error" })))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => { refetch(); }, [refetch]);

  return { data, loading, error, refetch };
}

/** Minimal replacement for a mutation hook: tracks pending/error manually. */
export function useApiMutation<TArgs extends any[], TResult>(fn: (...args: TArgs) => Promise<TResult>) {
  const [isPending, setIsPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const mutate = useCallback(
    async (...args: TArgs): Promise<TResult | undefined> => {
      setIsPending(true);
      setError(null);
      try {
        return await fn(...args);
      } catch (e) {
        setError(e instanceof ApiError ? e : new ApiError(500, { detail: "Unknown error" }));
        return undefined;
      } finally {
        setIsPending(false);
      }
    },
    [fn]
  );

  return { mutate, isPending, error };
}
