// 新しい請求の受付(US-1: 送信前に足りない書類を知らせる)
import { useEffect, useState } from "react";
import { api } from "./api.js";
import { useApp } from "./ui.jsx";

export default function NewClaim() {
  const { config, toast } = useApp();
  const [f, setF] = useState({ policy: "", illness: "", adm: "", dis: "", sname: "", sdate: "" });
  const [files, setFiles] = useState({ diag: [], rec: [], other: [] });
  const [pre, setPre] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const setFile = (k) => (e) => setFiles({ ...files, [k]: [...e.target.files] });

  const check = async () => {
    const r = await api("/api/precheck", { method: "POST", body: {
      admission_date: f.adm || null, discharge_date: f.dis || null, has_surgery: !!f.sname,
      has_diagnosis: files.diag.length > 0, has_receipt: files.rec.length > 0 } });
    setPre(r);
    return r;
  };
  // 入力が変わるたびに不足書類をチェックする(証券番号と傷病名は関係しない)
  useEffect(() => { check(); }, [f.adm, f.dis, f.sname, files]); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async () => {
    const p = await check();
    if (!p.ok && !confirm("足りない書類があります。このまま受け付けますか?(不備として差し戻しの対象になります)")) return;
    if (config.mode === "claude" && !confirm("Claudeで書類を確認します。APIの料金がかかります。")) return;
    const fd = new FormData();
    fd.append("policy_no", f.policy.trim());
    fd.append("illness_name", f.illness);
    fd.append("admission_date", f.adm);
    fd.append("discharge_date", f.dis);
    fd.append("surgeries", JSON.stringify(f.sname ? [{ name: f.sname, date: f.sdate || null }] : []));
    for (const k of ["diag", "rec", "other"]) for (const x of files[k]) fd.append("files", x);
    try {
      const c = await api("/api/claims", { method: "POST", body: fd });
      toast(`請求 ${c.id} を受け付けました`); location.hash = `#/claim/${c.id}`;
    } catch (e) { toast(e.message); }
  };

  return (
    <>
      <h1>新しい請求を受け付ける</h1>
      <div className="panel">
        <div className="formgrid">
          <label>証券番号</label><input placeholder="例: P-100101(合成データの契約)" value={f.policy} onChange={set("policy")} />
          <label>傷病名</label><input value={f.illness} onChange={set("illness")} />
          <label>入院日</label><input type="date" value={f.adm} onChange={set("adm")} />
          <label>退院日</label><input type="date" value={f.dis} onChange={set("dis")} />
          <label>手術</label>
          <div><input placeholder="手術名(なければ空欄)" value={f.sname} onChange={set("sname")} /> <input type="date" value={f.sdate} onChange={set("sdate")} /></div>
          <label>診断書</label><input type="file" accept="image/*,application/pdf" onChange={setFile("diag")} />
          <label>領収書</label><input type="file" accept="image/*,application/pdf" onChange={setFile("rec")} />
          <label>その他の書類</label><input type="file" accept="image/*,application/pdf" multiple onChange={setFile("other")} />
        </div>
        <div>
          {pre && !pre.ok && <div className="alert">足りない書類: {pre.missing.join("、")}</div>}
          {pre?.notes.map((n, i) => <div key={i} className="note small">{n}</div>)}
        </div>
        <div className="actions"><button className="primary" onClick={submit}>受け付けてAIで確認する</button></div>
        <div className="small muted">US-1: 送信前に、足りない書類をその場で知らせます。モックモードでは新しい書類は読めません(Claudeモードで試してください)。
          実在の人の書類はアップロードしないでください。</div>
      </div>
    </>
  );
}
