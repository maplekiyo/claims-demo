import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";

// path を読み込み、[データ, エラー, 読み直す関数] を返す
export default function useLoad(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const reload = useCallback(() => api(path).then((d) => { setData(d); setError(null); }, setError), [path]);
  useEffect(() => { reload(); }, [reload]);
  return [data, error, reload];
}
