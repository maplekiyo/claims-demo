// 画面全体で使う小さな部品。
import { createContext, useContext } from "react";

export const AppCtx = createContext(null);
export const useApp = () => useContext(AppCtx);

const STATUS_CLS = { "支払確定": "b-pay", "謝絶確定": "b-ng", "差し戻し": "b-ng", "承認待ち": "b-info", "査定待ち": "b-check",
  "AI処理中": "b-info", "AIエラー": "b-ng" };

export function StatusBadge({ s }) {
  return <span className={`badge ${STATUS_CLS[s] || ""}`}>{s}</span>;
}

export function RecBadge({ r }) {
  if (!r) return <span className="muted">-</span>;
  return <span className={`badge ${r === "支払" ? "b-pay" : "b-check"}`}>{r}</span>;
}

export const Panel = ({ title, className = "", children }) => (
  <div className={`panel ${className}`}>{title && <h2>{title}</h2>}{children}</div>
);

export const Quote = ({ text }) => (text ? <div className="quote">{text}</div> : null);
