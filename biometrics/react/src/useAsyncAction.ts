import { useCallback, useRef, useState } from 'react';
import { NexidApiError } from '@nexid/biometrics';

export interface AsyncState<T> { data: T | null; error: NexidApiError | Error | null; busy: boolean; }

/** Runs an API call with busy/error state; ignores results of superseded calls. */
export function useAsyncAction<A extends unknown[], T>(action: (...args: A) => Promise<T>) {
  const [state, setState] = useState<AsyncState<T>>({ data: null, error: null, busy: false });
  const latest = useRef(0);
  const run = useCallback(async (...args: A) => {
    const id = ++latest.current;
    setState(s => ({ ...s, busy: true, error: null }));
    try {
      const data = await action(...args);
      if (id === latest.current) setState({ data, error: null, busy: false });
      return data;
    } catch (e) {
      if (id === latest.current) setState({ data: null, error: e as Error, busy: false });
      return null;
    }
  }, [action]);
  return [state, run] as const;
}
