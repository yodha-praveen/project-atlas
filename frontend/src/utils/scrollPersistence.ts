import { useEffect, useRef } from "react";

export function saveScrollPosition(storageKey: string): void {
  try {
    sessionStorage.setItem(storageKey, String(window.scrollY));
  } catch {
    // Ignore storage errors
  }
}

export function clearScrollPosition(storageKey: string): void {
  try {
    sessionStorage.removeItem(storageKey);
  } catch {
    // Ignore storage errors
  }
}

export function useScrollRestoration(storageKey: string, isReady: boolean): void {
  const restoredRef = useRef(false);

  useEffect(() => {
    if (!isReady || restoredRef.current) return;
    restoredRef.current = true;
    try {
      const raw = sessionStorage.getItem(storageKey);
      const y = raw ? Number(raw) : 0;
      if (Number.isFinite(y) && y > 0) {
        requestAnimationFrame(() => {
          window.scrollTo(0, y);
        });
      }
    } catch {
      // Ignore storage errors
    }
  }, [storageKey, isReady]);
}
