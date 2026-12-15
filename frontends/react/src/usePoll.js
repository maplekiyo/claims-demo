import { useEffect } from "react";

// active のあいだ、ms ごとに fn を呼ぶ(AI処理中の請求を見張る)
export default function usePoll(fn, active, ms) {
  useEffect(() => {
    if (!active) return undefined;
    const h = setTimeout(fn, ms);
    return () => clearTimeout(h);
  });
}
