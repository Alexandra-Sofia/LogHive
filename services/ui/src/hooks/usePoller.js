import { useState, useEffect, useRef, useCallback } from "react";


/**
 * Poll an async function at a fixed interval.
 *
 * @param {() => Promise<any>} fn - Async function to poll.
 * @param {number} intervalMs - Poll interval in milliseconds.
 * @returns {{ data: any, error: string|null, loading: boolean, refresh: () => void }}
 */
export function usePoller(fn, intervalMs = 5000) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  const run = useCallback(async () => {
    try {
      const result = await fnRef.current();
      setData(result);
      setError(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    run();
    const id = setInterval(run, intervalMs);
    return () => clearInterval(id);
  }, [run, intervalMs]);

  return { data, error, loading, refresh: run };
}

