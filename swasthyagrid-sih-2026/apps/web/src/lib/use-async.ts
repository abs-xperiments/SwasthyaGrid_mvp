"use client";

import * as React from "react";

type Result<T> = { key: string; data: T | null; error: string | null };

/**
 * Small data-fetch hook: keeps every page's loading/error/empty handling identical.
 *
 * `loading` is *derived* by comparing the key of the settled result against the key
 * of the current request, rather than being set synchronously inside the effect.
 * That keeps the effect to a single job — start a request, cancel it on unmount —
 * and avoids the cascading re-render that a setState in the effect body causes.
 */
export function useAsync<T>(fn: () => Promise<T>, deps: React.DependencyList) {
  const [nonce, setNonce] = React.useState(0);
  const key = JSON.stringify([...deps, nonce]);

  const [result, setResult] = React.useState<Result<T>>({
    key: "",
    data: null,
    error: null,
  });

  // The fetcher is an inline arrow at every call site, so it is a new function on
  // every render. `key` is the real dependency; the effect deliberately re-runs on
  // key alone and reads the latest fetcher through the ref.
  const fnRef = React.useRef(fn);
  React.useEffect(() => {
    fnRef.current = fn;
  });

  React.useEffect(() => {
    let cancelled = false;
    fnRef
      .current()
      .then((data) => {
        if (!cancelled) setResult({ key, data, error: null });
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setResult({
            key,
            data: null,
            error: err instanceof Error ? err.message : "Unexpected error",
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [key]);

  const loading = result.key !== key;

  return {
    data: loading ? null : result.data,
    error: loading ? null : result.error,
    loading,
    reload: () => setNonce((n) => n + 1),
  };
}
