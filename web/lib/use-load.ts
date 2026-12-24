"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { api, ApiError } from "./api";

const POLL_MS = 2000;

/** Load data from the API, and keep reloading while `isPending` says it is unfinished. */
export function useLoad<T>(path: string, isPending?: (data: T) => boolean) {
  const router = useRouter();
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string>();
  const [round, setRound] = useState(0);
  const reload = useCallback(() => setRound((n) => n + 1), []);

  useEffect(() => {
    let current = true;
    api<T>(path)
      .then((loaded) => {
        if (!current) return;
        setData(loaded);
        setError(undefined);
      })
      .catch((problem: ApiError) => {
        if (!current) return;
        if (problem.status === 401) router.replace("/");
        else setError(problem.message);
      });
    return () => {
      current = false;
    };
  }, [path, round, router]);

  const pending = data !== undefined && !error && (isPending?.(data) ?? false);
  useEffect(() => {
    if (!pending) return;
    const timer = setInterval(reload, POLL_MS);
    return () => clearInterval(timer);
  }, [pending, reload]);

  return { data, error, reload };
}
