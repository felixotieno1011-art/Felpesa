import { useRef } from "react";
import { ApiError } from "../api/client";

/** One Idempotency-Key per payment intent. Same inputs -> same key, until the outcome is known. */
export function useIntentKey() {
  const ref = useRef<{ fp: string; key: string } | null>(null);
  return {
    get(fp: string): string {
      if (!ref.current || ref.current.fp !== fp) {
        ref.current = { fp, key: crypto.randomUUID() };
      }
      return ref.current.key;
    },
    clear() {
      ref.current = null;
    },
  };
}

/** True when we can't tell whether the server acted (network drop, 5xx): keep the key. */
export function isUncertain(err: unknown): boolean {
  return !(err instanceof ApiError) || err.status >= 500;
}
