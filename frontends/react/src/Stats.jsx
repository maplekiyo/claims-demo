// 操作記録と評価セット候補、架空約款
import { StatusBadge, useApp } from "./ui.jsx";
import useLoad from "./useLoad.js";

export function Stats() {
  const [s, error] = useLoad("/api/stats");
  if (error) return <div className="alert">{error.message}</div>;
  if (!s) return null;
  return (
    <>
      <h1>操作記録と評価セット候補</h1>
      <div className="panel"><h2>状態ごとの件数</h2>
        {Object.entries(s.by_status).map(([k, v]) => <span key={k}><StatusBadge s={k} /> {v}件 </span>)}
      </div>
      <div className="panel"><h2>判断時間(業務効果の指標)</h2>
        <div>確定した請求 {s.decided}件、AIの推奨と同じ判断 {s.agree}件、1件あたりの平均 {s.avg_decision_sec ?? "-"}秒</div>
        <div className="small muted">詳細画面を開いてから確定するまでの時間です。手作業の基準時間と比べて、半分以下になっているかを見ます。</div>
      </div>
      <div className="panel"><h2>評価セット候補(US-7)</h2>
        <div className="small muted">AIの読み取りを人が直した記録、AIの推奨と違う判断、承認での差し戻しです。次のゴールデンセットに足す候補になります。</div>
        <table><tbody>
          <tr><th>請求</th><th>日時</th><th>役割</th><th>操作</th><th>内容</th></tr>
          {s.eval_candidates.length ? s.eval_candidates.map((e, i) => (
            <tr key={i} className="click" onClick={() => (location.hash = `#/claim/${e.claim_id}`)}>
              <td>{e.claim_id}</td><td>{e.at}</td><td>{e.role}</td><td>{e.action}</td><td className="small">{JSON.stringify(e.detail)}</td>
            </tr>
          )) : <tr><td colSpan={5} className="muted">まだありません</td></tr>}
        </tbody></table>
      </div>
    </>
  );
}

export function Policy() {
  const { config } = useApp();
  return (
    <>
      <h1>架空約款(練習用)</h1>
      <div className="panel">
        <table><tbody>
          {Object.entries(config.clauses).map(([k, v]) => <tr key={k}><th style={{ width: 80 }}>{k}</th><td>{v}</td></tr>)}
        </tbody></table>
        <div className="small muted">実在の商品の条件ではありません。日数・金額の計算はこの条文どおりプログラムで行います。</div>
      </div>
    </>
  );
}
