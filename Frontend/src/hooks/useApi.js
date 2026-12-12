import { useEffect, useRef, useState } from "react";

export function useApi(fn, deps = [], options = {}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;

  async function reload({ silent = false } = {}) {
    if (!silent) setLoading(true);
    setError(null);
    try {
      const value = await fnRef.current();
      setData(value);
    } catch (e) {
      setError(e);
    } finally {
      if (!silent) setLoading(false);
    }
  }

  useEffect(() => { reload(); }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const ms = options.intervalMs;
    if (!ms) return undefined;
    const id = setInterval(() => reload({ silent: true }), ms);
    return () => clearInterval(id);
  }, [options.intervalMs, ...(deps || [])]); // eslint-disable-line react-hooks/exhaustive-deps

  return { data, error, loading, reload, setData };
}
