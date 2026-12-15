// 請求一覧
import { useState } from "react";
import { api, yen } from "./api.js";
import { RecBadge, StatusBadge, useApp } from "./ui.jsx";
import useLoad from "./useLoad.js";
import usePoll from "./usePoll.js";

const STATUSES = ["すべて", "受付済", "AI処理中", "査定待ち", "承認待ち", "差し戻し", "支払確定", "謝絶確定", "AIエラー"];

export default function ClaimList() {
  const { config, role, toast } = useApp();
  const [filter, setFilter] = useState("すべて");
  const [claims, error, reload] = useLoad("/api/claims");
  usePoll(reload, claims?.some((c) => c.status === "AI処理中"), 3000);
  if (error) return <div className="alert">{error.message}</div>;
  if (!claims) return null;

  const count = (s) => (s === "すべて" ? claims.length : claims.filter((c) => c.status === s).length);
  const rows = claims.filter((c) => filter === "すべて" || c.status === filter);

  const processAll = async () => {
    const n = claims.filter((c) => c.status === "受付済" || c.status === "AIエラー").length;
    if (config.mode === "claude" && !confirm(`${n}件をClaudeで確認します。APIの料金がかかります。続けますか?`)) return;
    const r = await api("/api/process_all", { method: "POST", body: { role } });
    toast(`${r.started}件の確認を始めました`); reload();
  };
  const reset = async () => {
    if (!confirm("すべての請求と操作記録を消して、合成データ30件を入れ直します。AIの結果のキャッシュは残ります。")) return;
    await api("/api/reset", { method: "POST" }); toast("初期状態に戻しました"); reload();
  };

  return (
    <>
      <h1>請求一覧</h1>
      <div className="toolbar tabs">
        {STATUSES.map((s) => (
          <button key={s} className={s === filter ? "on" : ""} onClick={() => setFilter(s)}>{s} {count(s)}</button>
        ))}
      </div>
      <div className="toolbar">
        <button className="primary" onClick={processAll}>受付済の請求をまとめてAIで確認する</button>
        <button onClick={reset}>データを初期状態に戻す</button>
        <span className="muted small">合成データ30件は、AIで確認するまで推奨が出ません。Claudeモードでは1件ごとに料金がかかります。</span>
      </div>
      <div className="panel">
        <table>
          <thead>
            <tr><th>請求</th><th>被保険者</th><th>傷病名(請求)</th><th>入院期間</th><th>状態</th><th>AI推奨</th>
              <th className="num">計算額</th><th>不備・確認理由</th><th>合成データの内容</th></tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id} className="click" onClick={() => (location.hash = `#/claim/${c.id}`)}>
                <td>{c.id}</td><td>{c.contract.insured_name}</td><td>{c.claim.illness_name}</td>
                <td>{c.claim.admission_date ? `${c.claim.admission_date}〜${c.claim.discharge_date || ""}` : <span className="muted">入院なし</span>}</td>
                <td><StatusBadge s={c.status} /></td><td><RecBadge r={c.recommendation} /></td>
                <td className="num">{c.result ? yen(c.amount) : "-"}</td>
                <td className="small">{c.reason_categories.join("、")}</td>
                <td className="small muted">{c.claim.title || ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
