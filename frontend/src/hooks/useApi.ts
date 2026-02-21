/* ── API 호출 훅 ─────────────────────────────────────────── */

import { useState, useCallback } from "react";
import { message } from "antd";
import api from "../services/api";

interface UseApiOptions {
  showError?: boolean;
}

export function useApi<T>(options: UseApiOptions = {}) {
  const { showError = true } = options;
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const request = useCallback(
    async (method: "get" | "post" | "put" | "delete", url: string, body?: unknown) => {
      setLoading(true);
      setError(null);
      try {
        const res =
          method === "get" || method === "delete"
            ? await api[method](url)
            : await api[method](url, body);
        setData(res.data);
        return res.data as T;
      } catch (err: unknown) {
        const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || "요청 실패";
        setError(msg);
        if (showError) message.error(msg);
        throw err;
      } finally {
        setLoading(false);
      }
    },
    [showError],
  );

  const get = useCallback((url: string) => request("get", url), [request]);
  const post = useCallback((url: string, body?: unknown) => request("post", url, body), [request]);
  const put = useCallback((url: string, body?: unknown) => request("put", url, body), [request]);
  const del = useCallback((url: string) => request("delete", url), [request]);

  return { data, loading, error, get, post, put, del };
}
