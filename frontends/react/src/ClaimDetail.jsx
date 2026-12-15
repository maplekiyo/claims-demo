// 請求の詳細: 書類の画像、AIの推奨と根拠、読み取り値の修正、計算、判断・承認
import { useEffect, useRef, useState } from "react";
import { api, CLAIM_MAP, DIAG, REC, yen } from "./api.js";
import { Panel, Quote, StatusBadge, useApp } from "./ui.jsx";
import useLoad from "./useLoad.js";
import usePoll from "./usePoll.js";

export default function ClaimDetail({ id }) {
  const { config, role, toast } = useApp();
  const [c, error, reload] = useLoad(`/api/claims/${id}`);
  // 詳細画面を開いてから判断するまでの時間(業務効果の指標)
  const timerStart = useRef(null);
  usePoll(reload, c?.status === "AI処理中", 2500);
  if (error) return <div className="alert">{error.message}</div>;
  if (!c) return null;

  const r = c.result;
  const editable = role === "査定担当" && c.status === "査定待ち";
  if (editable && !timerStart.current) timerStart.current = Date.now();

  // 操作を送り、結果を知らせて読み直す
  const go = async (fn, msg) => {
    try { await fn(); toast(msg); timerStart.current = null; reload(); } catch (e) { toast(e.message); }
  };
  const post = (path, body) => api(`/api/claims/${c.id}/${path}`, { method: "POST", body: { role, ...body } });

  return (
    <>
      <div className="toolbar">
        <a href="#/">← 一覧へ</a><h1 style={{ margin: "0 12px" }}>請求 {c.id}</h1><StatusBadge s={c.status} />
        <span className="muted small">{c.claim.title || ""}</span>
        {editable && <Timer start={timerStart.current} />}
      </div>
      <div className="grid">
        <div className="docview panel"><DocViewer c={c} /></div>
        <div>
          <ClaimPanel c={c} />
          {c.status === "AI処理中" && <div className="panel">AIが書類を確認しています。しばらくお待ちください。</div>}
          {c.status === "AIエラー" && <div className="panel alert">AIの処理に失敗しました。下の操作記録を見てください。</div>}
          {!r && ["受付済", "AIエラー"].includes(c.status) && (
            <div className="panel">
              <button className="primary" onClick={() => go(() => post("process"), "AIの確認を始めました")}>AIで確認する</button>
              {config.mode === "claude" && <span className="muted small"> Claude APIの料金がかかります</span>}
            </div>
          )}
          {r && (
            <>
              <Recommendation r={r} />
              <Deficiencies r={r} />
              <Fields key={c.updated_at} c={c} editable={editable} go={go} post={post} toast={toast} />
              <Calc r={r} />
              <Judgment r={r} />
            </>
          )}
          <Actions key={c.updated_at} c={c} role={role} config={config} go={go} post={post} timerStart={timerStart} />
          <Log events={c.events} />
        </div>
      </div>
    </>
  );
}

function Timer({ start }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const h = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(h); }, []);
  if (!start) return null;
  const s = Math.round((now - start) / 1000);
  return <span className="timer">判断にかかっている時間 {Math.floor(s / 60)}分{String(s % 60).padStart(2, "0")}秒</span>;
}

const DOC_NAMES = { "diagnosis.jpg": "診断書", "receipt.jpg": "領収書", "other.jpg": "その他" };

function DocViewer({ c }) {
  const [shown, setShown] = useState(c.files[0]);
  const docs = c.result?.documents || [];
  const label = (f) => docs.find((d) => d.file === f)?.doc_type || DOC_NAMES[f] || f;
  const url = shown && `/api/files/${c.id}/${encodeURIComponent(shown)}`;
  return (
    <>
      <div className="toolbar">
        {c.files.map((f) => <button key={f} className={f === shown ? "on" : ""} onClick={() => setShown(f)}>{label(f)}</button>)}
      </div>
      <div>{shown && (shown.toLowerCase().endsWith(".pdf") ? <iframe src={url} /> : <img src={url} alt={shown} />)}</div>
      <div className="muted small">添付書類(合成データ)。AIはこの画像だけを読み、請求のWeb入力は読みません。</div>
    </>
  );
}

function ClaimPanel({ c }) {
  const k = c.contract;
  const s = (c.claim.surgeries || []).map((x) => `${x.name}(${x.date})`).join("、") || "なし";
  return (
    <Panel title="請求内容(契約者のWeb入力)と契約">
      <table><tbody>
        <tr><th>被保険者</th><td>{k.insured_name}({c.policy_no})</td><th>入院日額</th><td>{yen(k.daily_amount)}</td></tr>
        <tr><th>傷病名</th><td>{c.claim.illness_name}</td><th>責任開始日</th><td>{k.coverage_start}</td></tr>
        <tr>
          <th>入院期間</th><td>{c.claim.admission_date ? `${c.claim.admission_date}〜${c.claim.discharge_date || ""}` : "入院なし"}</td>
          <th>過去の支払</th>
          <td className="small">
            {(k.history || []).length
              ? k.history.map((h, i) => <div key={i}>{h.illness} {h.admission}〜{h.discharge}({h.days_paid}日)</div>)
              : "なし"}
          </td>
        </tr>
        <tr><th>手術</th><td colSpan={3}>{s}</td></tr>
      </tbody></table>
    </Panel>
  );
}

function Recommendation({ r }) {
  const pay = r.recommendation === "支払";
  return (
    <Panel title="AIの推奨と根拠">
      <div className={`rec ${pay ? "pay" : "check"}`}>
        <div className="big">{r.recommendation}</div>
        <div>
          {pay
            ? <>計算額 <b>{yen(r.calc.total)}</b>。プログラムのチェックとAIの判断の両方で問題が見つかりませんでした。</>
            : "人の確認が必要です。支払うか謝絶するかは査定担当が決めます(AIは謝絶を推奨しません)。"}
          {r.needs_approval && <><br /><span className="small">確定すると査定責任者の承認に回ります(要確認または30万円以上)。</span></>}
        </div>
      </div>
      {r.reasons.filter((x) => x.category !== "不備").map((x, i) => (
        <div key={i} className="reason">
          <b>{x.category}</b>{x.clause && <span className="muted small"> {x.clause}</span>}
          <div>{x.text}</div><Quote text={x.evidence} />
        </div>
      ))}
      {r.notes.length > 0 && <div className="small muted">{r.notes.map((n, i) => <div key={i}>{n}</div>)}</div>}
      {r.mode === "mock" && <div className="small muted">モックで動いています。AIの出力は合成データの正解から作ったものです。</div>}
    </Panel>
  );
}

function Deficiencies({ r }) {
  return (
    <Panel title="書類の照合と不備">
      <div className="note small">{r.omission.text}</div>
      {r.deficiencies.length ? r.deficiencies.map((d, i) => (
        <div key={i} className="reason def">
          <b>{d.field}</b> {d.message}
          {(d.claim_value || d.doc_value) && <div className="small">請求・契約: {d.claim_value ?? "-"} / 書類: {d.doc_value ?? "-"}</div>}
        </div>
      )) : <div className="small">不備は見つかりませんでした。</div>}
    </Panel>
  );
}

// 読み取り結果の行を作る(診断書・領収書・手術)
function fieldRows(c) {
  const r = c.result;
  const rows = [];
  const add = (doc, key, label, val, src, claimVal) => rows.push({ ek: `${doc}.${key}`, label, val, src, claimVal });
  if (r.diagnosis) {
    rows.push({ head: "診断書" });
    DIAG.forEach(([k, l]) => add("diagnosis", k, l, r.diagnosis[k], r.diagnosis_sources[k],
      CLAIM_MAP[k] ? (k === "patient_name" ? c.contract.insured_name : c.claim[CLAIM_MAP[k]]) : undefined));
    (r.diagnosis.surgeries || []).forEach((s, i) => {
      add("diagnosis", `surgeries.${i}.name`, `手術${i + 1} 名称`, s.name, s.source?.name);
      add("diagnosis", `surgeries.${i}.date`, `手術${i + 1} 日付`, s.date, s.source?.date, (c.claim.surgeries || [])[i]?.date);
      add("diagnosis", `surgeries.${i}.setting`, `手術${i + 1} 入院中/外来`, s.setting, s.source?.setting);
    });
  }
  if (r.receipt) {
    rows.push({ head: "領収書" });
    REC.forEach(([k, l]) => add("receipt", k, l, r.receipt[k], r.receipt_sources[k],
      k === "patient_name" ? c.contract.insured_name : undefined));
  }
  return rows;
}

function Fields({ c, editable, go, post, toast }) {
  const [changed, setChanged] = useState({});   // 人が書き換えた値(項目キー → 値)
  const [reason, setReason] = useState("");
  const rows = fieldRows(c);
  const save = () => {
    if (!Object.keys(changed).length) return toast("直した値がありません");
    go(() => post("edit", { edits: changed, reason }), "直した値で計算し直しています");
  };
  return (
    <Panel title="AIの読み取り結果">
      <div className="small muted">赤は請求・契約と違う値、黄色は人が直した値です。
        {editable && "値を直すと、計算と推奨をやり直します(直した箇所は評価セットの候補になります)。"}</div>
      <table><tbody>
        <tr><th style={{ width: 120 }}>項目</th><th>読み取った値</th><th>書類の記載(根拠)</th><th>請求・契約</th></tr>
        {rows.map((x, i) => {
          if (x.head) return <tr key={i}><th colSpan={4}>{x.head}</th></tr>;
          const edited = x.ek in c.edits;
          const differ = x.claimVal != null && x.val
            && String(x.claimVal).replace(/\s/g, "") !== String(x.val).replace(/\s/g, "");
          return (
            <tr key={x.ek} className={edited ? "edited" : differ ? "diff" : ""}>
              <td>{x.label}</td>
              <td>
                {editable
                  ? <input style={{ width: "100%" }} value={changed[x.ek] ?? x.val ?? ""}
                      onChange={(e) => {
                        const v = e.target.value;
                        setChanged((m) => { const n = { ...m }; if (v === String(x.val ?? "")) delete n[x.ek]; else n[x.ek] = v; return n; });
                      }} />
                  : x.val ?? ""}
                {edited && <div className="small">人が修正した値</div>}
              </td>
              <td className="src">{x.src ?? ""}</td>
              <td className="small">{x.claimVal === undefined ? "" : x.claimVal ?? ""}</td>
            </tr>
          );
        })}
        {!c.result.diagnosis && !c.result.receipt && <tr><td colSpan={4} className="muted">読み取れた診断書・領収書はありません。</td></tr>}
      </tbody></table>
      {editable && (
        <div className="actions">
          <input placeholder="直した理由(例: 退院日を読み違えていた)" style={{ flex: 1 }} value={reason} onChange={(e) => setReason(e.target.value)} />
          <button onClick={save}>直した値で計算し直す</button>
        </div>
      )}
    </Panel>
  );
}

function Calc({ r }) {
  const k = r.calc;
  const prev = r.previous_stays || [];
  return (
    <Panel title="支払額の計算(プログラム)">
      <table><tbody>
        <tr><th>給付</th><th>計算式</th><th className="num">金額</th><th>メモ</th></tr>
        {k.lines.length ? k.lines.map((l, i) => (
          <tr key={i}><td>{l.item}</td><td>{l.formula}</td><td className="num">{yen(l.amount)}</td><td className="small">{l.note}</td></tr>
        )) : <tr><td colSpan={4} className="muted">支払対象の給付はありません。</td></tr>}
        <tr><th colSpan={2}>合計</th><th className="num">{yen(k.total)}</th><th></th></tr>
      </tbody></table>
      {prev.length > 0 && <div className="small muted">前回の退院から180日以内の入院: {
        prev.map((h) => `${h.illness}(${h.discharge}退院、${h.days_paid}日支払済)`).join("、")}</div>}
      <div className="small muted">日数・金額・日付の比較はAIではなくプログラムで計算しています。</div>
    </Panel>
  );
}

function Judgment({ r }) {
  if (r.judgment_error) return <div className="panel alert">当てはめの判断を取得できませんでした: {r.judgment_error}</div>;
  const j = r.judgment || {};
  const tp = j.treatment_purpose || {};
  const ev = j.earliest_illness_evidence || {};
  return (
    <Panel title="AIによる約款の当てはめ">
      <table><tbody>
        <tr><th style={{ width: 150 }}>入院の目的</th><td>{tp.judgment} <span className="small">{tp.reason}</span><Quote text={tp.evidence} /></td></tr>
        {(j.surgeries || []).map((s, i) => (
          <tr key={`s${i}`}><th>手術: {s.name}</th><td>{s.covered} <span className="small">{s.reason} {s.clause || ""}</span></td></tr>
        ))}
        <tr><th>発病の時期の手がかり</th><td>{ev.certainty} {ev.date || ""}<Quote text={ev.evidence} /></td></tr>
        {(j.same_illness_as_previous || []).map((s, i) => (
          <tr key={`p${i}`}><th>前回({s.previous_illness})と同じ病気か</th><td>{s.judgment} <span className="small">{s.reason}</span></td></tr>
        ))}
        {(j.other_concerns || []).map((s, i) => (
          <tr key={`o${i}`}><th>その他の指摘</th><td>{s.concern}<Quote text={s.evidence} /></td></tr>
        ))}
        <tr><th>まとめ</th><td>{j.summary}</td></tr>
      </tbody></table>
    </Panel>
  );
}

function Actions({ c, role, config, go, post, timerStart }) {
  const r = c.result;
  const d = c.decision;
  const [memo, setMemo] = useState("");
  const [comment, setComment] = useState("");
  const [letter, setLetter] = useState(r?.return_letter || "");
  const decide = (decision) => go(() => post("decide", {
    decision, memo, duration_sec: timerStart.current ? Math.round((Date.now() - timerStart.current) / 1000) : null,
  }), `${decision}で確定しました`);
  const rerun = () => {
    if (config.mode === "claude" && !confirm("Claudeで読み直します。APIの料金がかかります。")) return;
    go(() => api(`/api/claims/${c.id}/process?force=true`, { method: "POST", body: { role } }), "AIの確認をやり直しています");
  };
  const def = r && r.deficiencies.length > 0;

  return (
    <>
      {d && (
        <Panel title="査定の判断">
          <div><b>{d.decision}</b> {d.decision === "支払" ? yen(d.amount) : ""}
            <span className="muted small">({d.by}、{d.at}、AIの推奨: {d.ai_recommendation})</span></div>
          {d.memo && <div className="small">メモ: {d.memo}</div>}
          {c.approval && <div className="small">承認: {c.approval.approved ? "承認済み" : "差し戻し"} {c.approval.comment || ""}</div>}
        </Panel>
      )}
      {!d && c.approval && !c.approval.approved && <div className="panel alert">査定責任者から差し戻されました: {c.approval.comment}</div>}
      {c.returned && (
        <Panel title={`差し戻しの案内(${c.returned.at})`}>
          <pre className="letter">{c.returned.letter}</pre>
          <div className="small muted">デモなので実際には送っていません。</div>
        </Panel>
      )}
      {r && c.status === "査定待ち" && role === "受付担当" && (def ? (
        <Panel title="受付の操作: 不備の差し戻し">
          <div className="small muted">AIが作った案内の下書きです。直してから差し戻せます。</div>
          <textarea rows={10} value={letter} onChange={(e) => setLetter(e.target.value)} />
          <div className="actions"><button className="danger" onClick={() => go(() => post("return", { letter }), "差し戻しました")}>この内容で差し戻す</button></div>
        </Panel>
      ) : <div className="panel small">不備は見つかっていません。査定担当に役割を切り替えると判断できます。</div>)}
      {r && c.status === "査定待ち" && role === "査定担当" && (
        <Panel title="査定の操作">
          {def && <div className="alert small">書類に不備があるため支払では確定できません。受付担当に切り替えて差し戻すか、謝絶の判断をしてください。</div>}
          <textarea rows={3} placeholder="判断のメモ(AIの推奨と違う判断、謝絶、要確認を支払にするときは必須)" value={memo} onChange={(e) => setMemo(e.target.value)} />
          <div className="actions">
            <button className="primary" disabled={def} onClick={() => decide("支払")}>支払で確定({yen(r.calc.total)})</button>
            <button className="danger" onClick={() => decide("謝絶")}>謝絶で確定</button>
            <button onClick={rerun}>AIで確認し直す</button>
          </div>
          <div className="small muted">謝絶は人だけが決めます。謝絶と要確認の請求、30万円以上の支払は査定責任者の承認に回ります。</div>
        </Panel>
      )}
      {r && c.status === "承認待ち" && role === "査定責任者" && (
        <Panel title="承認の操作">
          <textarea rows={2} placeholder="コメント(差し戻すときは必須)" value={comment} onChange={(e) => setComment(e.target.value)} />
          <div className="actions">
            <button className="primary" onClick={() => go(() => post("approve", { approve: true, comment }), "承認しました")}>承認する</button>
            <button onClick={() => go(() => post("approve", { approve: false, comment }), "査定に差し戻しました")}>査定に差し戻す</button>
          </div>
        </Panel>
      )}
      {r && c.status === "承認待ち" && role !== "査定責任者" && <div className="panel small muted">承認は査定責任者の役割に切り替えると操作できます。</div>}
    </>
  );
}

function Log({ events }) {
  const fmt = (detail) => Object.entries(detail).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" / ");
  return (
    <Panel title="操作記録" className="log">
      <table><tbody>
        {events.map((e, i) => (
          <tr key={i}><td style={{ width: 150 }}>{e.at}</td><td style={{ width: 90 }}>{e.role}</td><td style={{ width: 140 }}>{e.action}</td><td>{fmt(e.detail)}</td></tr>
        ))}
      </tbody></table>
    </Panel>
  );
}
