import {useEffect, useRef, useState} from 'react';

export function useBannerRotation(page, count) {
  const [index, setIndex] = useState(0);
  const current = useRef(-1);

  function move(step) {
    const next = (current.current + step + count) % count;
    current.current = next;
    setIndex(next);
    try {
      sessionStorage.setItem('roamify-banner:' + page, String(next));
    } catch {
      // Private browsing may disable storage. The timer still works.
    }
  }

  useEffect(() => {
    if (current.current !== -1) return;
    try {
      const last = Number(sessionStorage.getItem('roamify-banner:' + page) ?? -1);
      if (Number.isInteger(last) && last >= 0 && last < count) {
        current.current = last;
      }
    } catch {
      current.current = Math.floor(Math.random() * count) - 1;
    }
    move(1);
  }, [page, count]);

  useEffect(() => {
    const timer = window.setTimeout(() => move(1), 60000);
    return () => window.clearTimeout(timer);
  }, [index, page, count]);

  return [index, move];
}
