// 入院・手術給付金 請求デモ(Tailwind案)。素のHTML案の app.js と同じ処理で、見た目だけ Tailwind のクラスで付ける。
// クラスを足したら frontends/tailwind で npm run build を実行して tailwind.css を作り直す。
const $ = (s, el = document) => el.querySelector(s);
const main = $("#main");
let CONFIG = null;
let timerStart = null;   // 詳細画面を開いてから判断するまでの時間(業務効果の指標)
let poll = null;

const DIAG = [
  ["patient_name", "患者氏名"], ["birth_date", "生年月日"], ["illness_name", "傷病名"], ["onset_date", "発病日"],
  ["first_visit_date", "初診日"], ["admission_date", "入院日"], ["discharge_date", "退院日"],
  ["admission_purpose", "入院の目的"], ["clinical_notes", "経過・所見"], ["hospital_name", "医療機関名"],
  ["doctor_name", "医師名"], ["issue_date", "発行日"],
];
const REC = [
  ["patient_name", "患者氏名"], ["hospital_name", "医療機関名"], ["period_from", "診療期間(自)"],
  ["period_to", "診療期間(至)"], ["care_type", "診療区分"], ["amount", "領収金額"], ["issue_date", "発行日"],
];
const CLAIM_MAP = { patient_name: "claimant_name", admission_date: "admission_date", discharge_date: "discharge_date",
  illness_name: "illness_name" };

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const yen = (n) => (n == null ? "-" : n.toLocaleString("ja-JP") + "円");
const role = () => $("#role").value;

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(t._h); t._h = setTimeout(() => (t.hidden = true), 3500);
}

async function api(path, opt = {}) {
  const res = await fetch(path, opt.body && !(opt.body instanceof FormData)
    ? { ...opt, headers: { "Content-Type": "application/json" }, body: JSON.stringify(opt.body) } : opt);
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch (e) { /* noop */ }
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return res.json();
}

// バッジの色(Tailwind がクラス名を見つけられるよう、文字列のまま書く)
const BADGE = "inline-block px-2 py-0.5 rounded-full text-xs font-medium ring-1 ring-inset whitespace-nowrap";
const PAY = "bg-emerald-50 text-emerald-700 ring-emerald-200";
const CHECK = "bg-amber-50 text-amber-800 ring-amber-200";
const NG = "bg-rose-50 text-rose-700 ring-rose-200";
const INFO = "bg-indigo-50 text-indigo-700 ring-indigo-200";
// 押された状態のボタン(タブ、書類の切り替え)は aria-pressed で色を変える
const TOGGLE = "aria-pressed:!bg-slate-900 aria-pressed:!text-white aria-pressed:!border-slate-900";

function statusBadge(s) {
  const cls = { "支払確定": PAY, "謝絶確定": NG, "差し戻し": NG, "承認待ち": INFO, "査定待ち": CHECK,
    "AI処理中": INFO, "AIエラー": NG }[s] || "bg-slate-50 text-slate-600 ring-slate-200";
  return `<span class="${BADGE} ${cls}">${esc(s)}</span>`;
}
function recBadge(r) {
  if (!r) return '<span class="text-slate-500">-</span>';
  return `<span class="${BADGE} ${r === "支払" ? PAY : CHECK}">${esc(r)}</span>`;
}

// ------------------------------------------------------------------ 一覧
let listFilter = "すべて";
async function renderList() {
  const claims = await api("/api/claims");
  const statuses = ["すべて", "受付済", "AI処理中", "査定待ち", "承認待ち", "差し戻し", "支払確定", "謝絶確定", "AIエラー"];
  const count = (s) => (s === "すべて" ? claims.length : claims.filter((c) => c.status === s).length);
  const rows = claims.filter((c) => listFilter === "すべて" || c.status === listFilter);
  main.innerHTML = `
    <h1>請求一覧</h1>
    <div class="flex gap-1.5 items-center flex-wrap mb-3">${statuses.map((s) => `<button data-s="${s}" class="${TOGGLE}" aria-pressed="${s === listFilter}">${s} ${count(s)}</button>`).join("")}</div>
    <div class="flex gap-2 items-center flex-wrap mb-3">
      <button class="!bg-indigo-600 !text-white !border-indigo-600 hover:!bg-indigo-700" id="all">受付済の請求をまとめてAIで確認する</button>
      <button id="reset">データを初期状態に戻す</button>
      <span class="text-xs text-slate-500">合成データ30件は、AIで確認するまで推奨が出ません。Claudeモードでは1件ごとに料金がかかります。</span>
    </div>
    <div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><table>
      <tr><th>請求</th><th>被保険者</th><th>傷病名(請求)</th><th>入院期間</th><th>状態</th><th>AI推奨</th><th class="text-right tabular-nums">計算額</th><th>不備・確認理由</th><th>合成データの内容</th></tr>
      ${rows.map((c) => `<tr class="cursor-pointer hover:bg-indigo-50/60" data-id="${c.id}">
        <td>${c.id}</td><td>${esc(c.contract.insured_name)}</td><td>${esc(c.claim.illness_name)}</td>
        <td>${c.claim.admission_date ? esc(c.claim.admission_date) + "〜" + esc(c.claim.discharge_date || "") : '<span class="text-slate-500">入院なし</span>'}</td>
        <td>${statusBadge(c.status)}</td><td>${recBadge(c.recommendation)}</td>
        <td class="text-right tabular-nums">${c.result ? yen(c.amount) : "-"}</td>
        <td class="text-xs">${c.reason_categories.map(esc).join("、")}</td>
        <td class="text-xs text-slate-500">${esc(c.claim.title || "")}</td></tr>`).join("")}
    </table></div>`;
  main.querySelectorAll("[data-s]").forEach((b) => (b.onclick = () => { listFilter = b.dataset.s; renderList(); }));
  main.querySelectorAll("tr[data-id]").forEach((tr) => (tr.onclick = () => (location.hash = `#/claim/${tr.dataset.id}`)));
  $("#all").onclick = async () => {
    const n = claims.filter((c) => c.status === "受付済" || c.status === "AIエラー").length;
    if (CONFIG.mode === "claude" && !confirm(`${n}件をClaudeで確認します。APIの料金がかかります。続けますか?`)) return;
    const r = await api("/api/process_all", { method: "POST", body: { role: role() } });
    toast(`${r.started}件の確認を始めました`); renderList();
  };
  $("#reset").onclick = async () => {
    if (!confirm("すべての請求と操作記録を消して、合成データ30件を入れ直します。AIの結果のキャッシュは残ります。")) return;
    await api("/api/reset", { method: "POST" }); toast("初期状態に戻しました"); renderList();
  };
  if (claims.some((c) => c.status === "AI処理中")) poll = setTimeout(renderList, 3000);
}

// ------------------------------------------------------------------ 詳細
async function renderClaim(id) {
  const c = await api(`/api/claims/${id}`);
  const r = c.result;
  const editable = role() === "査定担当" && c.status === "査定待ち";
  if (editable && !timerStart) timerStart = Date.now();
  main.innerHTML = `
    <div class="flex gap-2 items-center flex-wrap mb-3"><a href="#/">← 一覧へ</a><h1 class="!my-0 mx-3">請求 ${c.id}</h1>${statusBadge(c.status)}
      <span class="text-xs text-slate-500">${esc(c.claim.title || "")}</span>
      ${editable ? '<span class="tabular-nums text-slate-500 text-sm" id="timer"></span>' : ""}</div>
    <div class="grid grid-cols-[minmax(380px,1fr)_minmax(480px,1.15fr)] gap-4 items-start">
      <div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4 sticky top-20 [&_img]:w-full [&_img]:border [&_img]:border-slate-200 [&_img]:rounded [&_iframe]:w-full [&_iframe]:h-[80vh] [&_iframe]:border">${docViewer(c)}</div>
      <div>
        ${claimPanel(c)}
        ${c.status === "AI処理中" ? '<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4">AIが書類を確認しています。しばらくお待ちください。</div>' : ""}
        ${c.status === "AIエラー" ? '<div class="bg-red-50 text-red-700 border border-red-200 rounded-xl px-5 py-4 mb-4">AIの処理に失敗しました。下の操作記録を見てください。</div>' : ""}
        ${!r && ["受付済", "AIエラー"].includes(c.status) ? `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><button class="!bg-indigo-600 !text-white !border-indigo-600 hover:!bg-indigo-700" id="run">AIで確認する</button>
          ${CONFIG.mode === "claude" ? '<span class="text-xs text-slate-500"> Claude APIの料金がかかります</span>' : ""}</div>` : ""}
        ${r ? recommendationPanel(c) + deficiencyPanel(c) + fieldsPanel(c, editable) + calcPanel(c) + judgePanel(c) : ""}
        ${actionPanel(c)}
        ${logPanel(c)}
      </div>
    </div>`;
  bindDoc(c);
  bindActions(c);
  if (editable) tick();
  if (c.status === "AI処理中") poll = setTimeout(() => renderClaim(id), 2500);
}

function tick() {
  const el = $("#timer");
  if (!el || !timerStart) return;
  const s = Math.round((Date.now() - timerStart) / 1000);
  el.textContent = `判断にかかっている時間 ${Math.floor(s / 60)}分${String(s % 60).padStart(2, "0")}秒`;
  poll = setTimeout(tick, 1000);
}

function docViewer(c) {
  const names = { "diagnosis.jpg": "診断書", "receipt.jpg": "領収書", "other.jpg": "その他" };
  const docs = (c.result?.documents || []);
  const label = (f) => docs.find((d) => d.file === f)?.doc_type || names[f] || f;
  return `<div class="flex gap-2 items-center flex-wrap mb-3">${c.files.map((f, i) => `<button data-f="${esc(f)}" class="${TOGGLE}" aria-pressed="${i === 0}">${esc(label(f))}</button>`).join("")}</div>
    <div id="docbox"></div>
    <div class="text-xs text-slate-500">添付書類(合成データ)。AIはこの画像だけを読み、請求のWeb入力は読みません。</div>`;
}
function bindDoc(c) {
  const show = (f) => {
    const url = `/api/files/${c.id}/${encodeURIComponent(f)}`;
    $("#docbox").innerHTML = f.toLowerCase().endsWith(".pdf") ? `<iframe src="${url}"></iframe>` : `<img src="${url}" alt="${esc(f)}">`;
    main.querySelectorAll("[data-f]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.f === f));
  };
  main.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => show(b.dataset.f)));
  if (c.files.length) show(c.files[0]);
}

function claimPanel(c) {
  const k = c.contract;
  const s = (c.claim.surgeries || []).map((x) => `${esc(x.name)}(${esc(x.date)})`).join("、") || "なし";
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>請求内容(契約者のWeb入力)と契約</h2>
    <table>
      <tr><th>被保険者</th><td>${esc(k.insured_name)}(${esc(c.policy_no)})</td><th>入院日額</th><td>${yen(k.daily_amount)}</td></tr>
      <tr><th>傷病名</th><td>${esc(c.claim.illness_name)}</td><th>責任開始日</th><td>${esc(k.coverage_start)}</td></tr>
      <tr><th>入院期間</th><td>${c.claim.admission_date ? esc(c.claim.admission_date) + "〜" + esc(c.claim.discharge_date || "") : "入院なし"}</td>
          <th>過去の支払</th><td class="text-xs">${(k.history || []).map((h) => `${esc(h.illness)} ${esc(h.admission)}〜${esc(h.discharge)}(${h.days_paid}日)`).join("<br>") || "なし"}</td></tr>
      <tr><th>手術</th><td colspan="3">${s}</td></tr>
    </table></div>`;
}

function recommendationPanel(c) {
  const r = c.result;
  const pay = r.recommendation === "支払";
  const reasons = r.reasons.filter((x) => x.category !== "不備");
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>AIの推奨と根拠</h2>
    <div class="flex items-center gap-4 px-4 py-3 rounded-xl mb-3 ${pay ? "bg-emerald-50 text-emerald-900" : "bg-amber-50 text-amber-900"}"><div class="text-2xl font-bold">${esc(r.recommendation)}</div>
      <div>${pay ? `計算額 <b>${yen(r.calc.total)}</b>。プログラムのチェックとAIの判断の両方で問題が見つかりませんでした。`
        : "人の確認が必要です。支払うか謝絶するかは査定担当が決めます(AIは謝絶を推奨しません)。"}
      ${r.needs_approval ? '<br><span class="text-xs">確定すると査定責任者の承認に回ります(要確認または30万円以上)。</span>' : ""}</div></div>
    ${reasons.map((x) => `<div class="border-l-4 border-amber-400 bg-amber-50/60 px-3 py-1.5 my-1.5 rounded-r"><b>${esc(x.category)}</b>${x.clause ? ` <span class="text-xs text-slate-500">${esc(x.clause)}</span>` : ""}
      <div>${esc(x.text)}</div>${x.evidence ? `<div class="text-xs text-slate-500 mt-0.5 before:content-['書類の記載:_']">${esc(x.evidence)}</div>` : ""}</div>`).join("")}
    ${r.notes.length ? `<div class="text-xs text-slate-500">${r.notes.map(esc).join("<br>")}</div>` : ""}
    ${r.mode === "mock" ? '<div class="text-xs text-slate-500">モックで動いています。AIの出力は合成データの正解から作ったものです。</div>' : ""}
    </div>`;
}

function deficiencyPanel(c) {
  const r = c.result;
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>書類の照合と不備</h2>
    <div class="bg-indigo-50 text-indigo-900 rounded-lg px-3 py-2 my-2 text-xs">${esc(r.omission.text)}</div>
    ${r.deficiencies.length ? r.deficiencies.map((d) => `<div class="border-l-4 border-rose-500 bg-rose-50/70 px-3 py-1.5 my-1.5 rounded-r"><b>${esc(d.field)}</b> ${esc(d.message)}
      ${d.claim_value || d.doc_value ? `<div class="text-xs">請求・契約: ${esc(d.claim_value ?? "-")} / 書類: ${esc(d.doc_value ?? "-")}</div>` : ""}</div>`).join("")
      : '<div class="text-xs">不備は見つかりませんでした。</div>'}
    </div>`;
}

function fieldsPanel(c, editable) {
  const r = c.result;
  const rows = [];
  const add = (doc, key, label, val, src, claimVal) => {
    const ek = `${doc}.${key}`;
    const edited = ek in c.edits;
    const differ = claimVal !== undefined && claimVal !== null && val && String(claimVal).replace(/\s/g, "") !== String(val).replace(/\s/g, "");
    rows.push(`<tr class="${edited ? "bg-yellow-50" : differ ? "bg-rose-50" : ""}"><td>${esc(label)}</td>
      <td>${editable ? `<input data-k="${ek}" value="${esc(val ?? "")}" data-orig="${esc(val ?? "")}" class="w-full">` : esc(val ?? "")}
        ${edited ? '<div class="text-xs">人が修正した値</div>' : ""}</td>
      <td class="text-slate-500 text-xs">${esc(src ?? "")}</td><td class="text-xs">${claimVal === undefined ? "" : esc(claimVal ?? "")}</td></tr>`);
  };
  if (r.diagnosis) {
    rows.push('<tr><th colspan="4">診断書</th></tr>');
    DIAG.forEach(([k, l]) => add("diagnosis", k, l, r.diagnosis[k], r.diagnosis_sources[k],
      CLAIM_MAP[k] ? (k === "patient_name" ? c.contract.insured_name : c.claim[CLAIM_MAP[k]]) : undefined));
    (r.diagnosis.surgeries || []).forEach((s, i) => {
      add("diagnosis", `surgeries.${i}.name`, `手術${i + 1} 名称`, s.name, s.source?.name);
      add("diagnosis", `surgeries.${i}.date`, `手術${i + 1} 日付`, s.date, s.source?.date, (c.claim.surgeries || [])[i]?.date);
      add("diagnosis", `surgeries.${i}.setting`, `手術${i + 1} 入院中/外来`, s.setting, s.source?.setting);
    });
  }
  if (r.receipt) {
    rows.push('<tr><th colspan="4">領収書</th></tr>');
    REC.forEach(([k, l]) => add("receipt", k, l, r.receipt[k], r.receipt_sources[k],
      k === "patient_name" ? c.contract.insured_name : undefined));
  }
  if (!r.diagnosis && !r.receipt) rows.push('<tr><td colspan="4" class="text-slate-500">読み取れた診断書・領収書はありません。</td></tr>');
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>AIの読み取り結果</h2>
    <div class="text-xs text-slate-500">赤は請求・契約と違う値、黄色は人が直した値です。${editable ? "値を直すと、計算と推奨をやり直します(直した箇所は評価セットの候補になります)。" : ""}</div>
    <table><tr><th class="w-[120px]">項目</th><th>読み取った値</th><th>書類の記載(根拠)</th><th>請求・契約</th></tr>${rows.join("")}</table>
    ${editable ? `<div class="flex gap-2 flex-wrap mt-3 items-center"><input id="editReason" placeholder="直した理由(例: 退院日を読み違えていた)" class="flex-1">
      <button id="saveEdits">直した値で計算し直す</button></div>` : ""}
  </div>`;
}

function calcPanel(c) {
  const k = c.result.calc;
  const prev = c.result.previous_stays || [];
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>支払額の計算(プログラム)</h2>
    <table><tr><th>給付</th><th>計算式</th><th class="text-right tabular-nums">金額</th><th>メモ</th></tr>
    ${k.lines.map((l) => `<tr><td>${esc(l.item)}</td><td>${esc(l.formula)}</td><td class="text-right tabular-nums">${yen(l.amount)}</td><td class="text-xs">${esc(l.note)}</td></tr>`).join("")
      || '<tr><td colspan="4" class="text-slate-500">支払対象の給付はありません。</td></tr>'}
    <tr><th colspan="2">合計</th><th class="text-right tabular-nums">${yen(k.total)}</th><th></th></tr></table>
    ${prev.length ? `<div class="text-xs text-slate-500">前回の退院から180日以内の入院: ${prev.map((h) => `${esc(h.illness)}(${esc(h.discharge)}退院、${h.days_paid}日支払済)`).join("、")}</div>` : ""}
    <div class="text-xs text-slate-500">日数・金額・日付の比較はAIではなくプログラムで計算しています。</div></div>`;
}

function judgePanel(c) {
  const j = c.result.judgment || {};
  if (c.result.judgment_error) return `<div class="bg-red-50 text-red-700 border border-red-200 rounded-xl px-5 py-4 mb-4">当てはめの判断を取得できませんでした: ${esc(c.result.judgment_error)}</div>`;
  const tp = j.treatment_purpose || {};
  const ev = j.earliest_illness_evidence || {};
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>AIによる約款の当てはめ</h2>
    <table>
      <tr><th class="w-[150px]">入院の目的</th><td>${esc(tp.judgment)} <span class="text-xs">${esc(tp.reason)}</span>${tp.evidence ? `<div class="text-xs text-slate-500 mt-0.5 before:content-['書類の記載:_']">${esc(tp.evidence)}</div>` : ""}</td></tr>
      ${(j.surgeries || []).map((s) => `<tr><th>手術: ${esc(s.name)}</th><td>${esc(s.covered)} <span class="text-xs">${esc(s.reason)} ${esc(s.clause || "")}</span></td></tr>`).join("")}
      <tr><th>発病の時期の手がかり</th><td>${esc(ev.certainty)} ${esc(ev.date || "")}${ev.evidence ? `<div class="text-xs text-slate-500 mt-0.5 before:content-['書類の記載:_']">${esc(ev.evidence)}</div>` : ""}</td></tr>
      ${(j.same_illness_as_previous || []).map((s) => `<tr><th>前回(${esc(s.previous_illness)})と同じ病気か</th><td>${esc(s.judgment)} <span class="text-xs">${esc(s.reason)}</span></td></tr>`).join("")}
      ${(j.other_concerns || []).map((s) => `<tr><th>その他の指摘</th><td>${esc(s.concern)}${s.evidence ? `<div class="text-xs text-slate-500 mt-0.5 before:content-['書類の記載:_']">${esc(s.evidence)}</div>` : ""}</td></tr>`).join("")}
      <tr><th>まとめ</th><td>${esc(j.summary)}</td></tr>
    </table></div>`;
}

function actionPanel(c) {
  const r = c.result;
  const R = role();
  const d = c.decision;
  let html = "";
  if (d) {
    html += `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>査定の判断</h2><div><b>${esc(d.decision)}</b> ${d.decision === "支払" ? yen(d.amount) : ""}
      <span class="text-xs text-slate-500">(${esc(d.by)}、${esc(d.at)}、AIの推奨: ${esc(d.ai_recommendation)})</span></div>
      ${d.memo ? `<div class="text-xs">メモ: ${esc(d.memo)}</div>` : ""}
      ${c.approval ? `<div class="text-xs">承認: ${c.approval.approved ? "承認済み" : "差し戻し"} ${esc(c.approval.comment || "")}</div>` : ""}</div>`;
  } else if (c.approval && !c.approval.approved) {
    html += `<div class="bg-red-50 text-red-700 border border-red-200 rounded-xl px-5 py-4 mb-4">査定責任者から差し戻されました: ${esc(c.approval.comment)}</div>`;
  }
  if (c.returned) {
    html += `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>差し戻しの案内(${esc(c.returned.at)})</h2><pre class="whitespace-pre-wrap font-sans bg-slate-50 border border-slate-200 p-3 rounded-lg">${esc(c.returned.letter)}</pre>
      <div class="text-xs text-slate-500">デモなので実際には送っていません。</div></div>`;
  }
  if (!r) return html;
  if (c.status === "査定待ち" && R === "受付担当") {
    html += r.deficiencies.length ? `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>受付の操作: 不備の差し戻し</h2>
      <div class="text-xs text-slate-500">AIが作った案内の下書きです。直してから差し戻せます。</div>
      <textarea id="letter" rows="10">${esc(r.return_letter)}</textarea>
      <div class="flex gap-2 flex-wrap mt-3 items-center"><button class="!bg-rose-600 !text-white !border-rose-600 hover:!bg-rose-700" id="doReturn">この内容で差し戻す</button></div></div>`
      : `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4 text-xs">不備は見つかっていません。査定担当に役割を切り替えると判断できます。</div>`;
  }
  if (c.status === "査定待ち" && R === "査定担当") {
    const def = r.deficiencies.length > 0;
    html += `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>査定の操作</h2>
      ${def ? '<div class="bg-red-50 text-red-700 rounded-lg px-3 py-2 my-2 text-xs">書類に不備があるため支払では確定できません。受付担当に切り替えて差し戻すか、謝絶の判断をしてください。</div>' : ""}
      <textarea id="memo" rows="3" placeholder="判断のメモ(AIの推奨と違う判断、謝絶、要確認を支払にするときは必須)"></textarea>
      <div class="flex gap-2 flex-wrap mt-3 items-center">
        <button class="!bg-indigo-600 !text-white !border-indigo-600 hover:!bg-indigo-700" id="pay" ${def ? "disabled" : ""}>支払で確定(${yen(r.calc.total)})</button>
        <button class="!bg-rose-600 !text-white !border-rose-600 hover:!bg-rose-700" id="deny">謝絶で確定</button>
        <button id="rerun">AIで確認し直す</button>
      </div>
      <div class="text-xs text-slate-500">謝絶は人だけが決めます。謝絶と要確認の請求、30万円以上の支払は査定責任者の承認に回ります。</div></div>`;
  }
  if (c.status === "承認待ち" && R === "査定責任者") {
    html += `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>承認の操作</h2>
      <textarea id="comment" rows="2" placeholder="コメント(差し戻すときは必須)"></textarea>
      <div class="flex gap-2 flex-wrap mt-3 items-center"><button class="!bg-indigo-600 !text-white !border-indigo-600 hover:!bg-indigo-700" id="approve">承認する</button><button id="reject">査定に差し戻す</button></div></div>`;
  }
  if (c.status === "承認待ち" && R !== "査定責任者") html += '<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4 text-xs text-slate-500">承認は査定責任者の役割に切り替えると操作できます。</div>';
  return html;
}

function bindActions(c) {
  const go = async (fn, msg) => {
    try { await fn(); toast(msg); timerStart = null; renderClaim(c.id); } catch (e) { toast(e.message); }
  };
  const on = (id, f) => { const el = $("#" + id); if (el) el.onclick = f; };
  on("run", () => go(() => api(`/api/claims/${c.id}/process`, { method: "POST", body: { role: role() } }), "AIの確認を始めました"));
  on("rerun", () => {
    if (CONFIG.mode === "claude" && !confirm("Claudeで読み直します。APIの料金がかかります。")) return;
    go(() => api(`/api/claims/${c.id}/process?force=true`, { method: "POST", body: { role: role() } }), "AIの確認をやり直しています");
  });
  on("doReturn", () => go(() => api(`/api/claims/${c.id}/return`, { method: "POST", body: { role: role(), letter: $("#letter").value } }), "差し戻しました"));
  const decide = (decision) => go(() => api(`/api/claims/${c.id}/decide`, { method: "POST",
    body: { role: role(), decision, memo: $("#memo").value, duration_sec: timerStart ? Math.round((Date.now() - timerStart) / 1000) : null } }),
    `${decision}で確定しました`);
  on("pay", () => decide("支払"));
  on("deny", () => decide("謝絶"));
  on("approve", () => go(() => api(`/api/claims/${c.id}/approve`, { method: "POST", body: { role: role(), approve: true, comment: $("#comment").value } }), "承認しました"));
  on("reject", () => go(() => api(`/api/claims/${c.id}/approve`, { method: "POST", body: { role: role(), approve: false, comment: $("#comment").value } }), "査定に差し戻しました"));
  on("saveEdits", () => {
    const edits = {};
    main.querySelectorAll("input[data-k]").forEach((i) => { if (i.value !== i.dataset.orig) edits[i.dataset.k] = i.value; });
    if (!Object.keys(edits).length) return toast("直した値がありません");
    go(() => api(`/api/claims/${c.id}/edit`, { method: "POST", body: { role: role(), edits, reason: $("#editReason").value } }), "直した値で計算し直しています");
  });
}

function logPanel(c) {
  return `<div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4 [&_td]:text-xs"><h2>操作記録</h2><table>
    ${c.events.map((e) => `<tr><td class="w-[150px]">${esc(e.at)}</td><td class="w-[90px]">${esc(e.role)}</td><td class="w-[140px]">${esc(e.action)}</td>
      <td>${esc(Object.entries(e.detail).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : v}`).join(" / "))}</td></tr>`).join("")}
  </table></div>`;
}

// ------------------------------------------------------------------ 新しい請求(受付)
function renderNew() {
  main.innerHTML = `<h1>新しい請求を受け付ける</h1>
    <div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><div class="grid grid-cols-[160px_1fr] gap-x-3 gap-y-2 items-center max-w-3xl">
      <label>証券番号</label><input id="policy" placeholder="例: P-100101(合成データの契約)">
      <label>傷病名</label><input id="illness">
      <label>入院日</label><input id="adm" type="date">
      <label>退院日</label><input id="dis" type="date">
      <label>手術</label><div><input id="sname" placeholder="手術名(なければ空欄)"> <input id="sdate" type="date"></div>
      <label>診断書</label><input id="fdiag" type="file" accept="image/*,application/pdf">
      <label>領収書</label><input id="frec" type="file" accept="image/*,application/pdf">
      <label>その他の書類</label><input id="fother" type="file" accept="image/*,application/pdf" multiple>
    </div>
    <div id="pre"></div>
    <div class="flex gap-2 flex-wrap mt-3 items-center"><button class="!bg-indigo-600 !text-white !border-indigo-600 hover:!bg-indigo-700" id="submit">受け付けてAIで確認する</button></div>
    <div class="text-xs text-slate-500">US-1: 送信前に、足りない書類をその場で知らせます。モックモードでは新しい書類は読めません(Claudeモードで試してください)。
      実在の人の書類はアップロードしないでください。</div></div>`;
  const form = () => ({ admission_date: $("#adm").value || null, discharge_date: $("#dis").value || null,
    has_surgery: !!$("#sname").value, has_diagnosis: !!$("#fdiag").files.length, has_receipt: !!$("#frec").files.length });
  const check = async () => {
    const r = await api("/api/precheck", { method: "POST", body: form() });
    $("#pre").innerHTML = (r.ok ? "" : `<div class="bg-red-50 text-red-700 rounded-lg px-3 py-2 my-2">足りない書類: ${r.missing.join("、")}</div>`) + r.notes.map((n) => `<div class="bg-indigo-50 text-indigo-900 rounded-lg px-3 py-2 my-2 text-xs">${esc(n)}</div>`).join("");
    return r;
  };
  main.querySelectorAll("input").forEach((i) => (i.onchange = check));
  check();
  $("#submit").onclick = async () => {
    const pre = await check();
    if (!pre.ok && !confirm("足りない書類があります。このまま受け付けますか?(不備として差し戻しの対象になります)")) return;
    if (CONFIG.mode === "claude" && !confirm("Claudeで書類を確認します。APIの料金がかかります。")) return;
    const fd = new FormData();
    fd.append("policy_no", $("#policy").value.trim());
    fd.append("illness_name", $("#illness").value);
    fd.append("admission_date", $("#adm").value);
    fd.append("discharge_date", $("#dis").value);
    fd.append("surgeries", JSON.stringify($("#sname").value ? [{ name: $("#sname").value, date: $("#sdate").value || null }] : []));
    for (const id of ["fdiag", "frec", "fother"]) for (const f of $("#" + id).files) fd.append("files", f);
    try {
      const c = await api("/api/claims", { method: "POST", body: fd });
      toast(`請求 ${c.id} を受け付けました`); location.hash = `#/claim/${c.id}`;
    } catch (e) { toast(e.message); }
  };
}

// ------------------------------------------------------------------ 操作記録と評価セット候補
async function renderStats() {
  const s = await api("/api/stats");
  main.innerHTML = `<h1>操作記録と評価セット候補</h1>
    <div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>状態ごとの件数</h2>${Object.entries(s.by_status).map(([k, v]) => `${statusBadge(k)} ${v}件`).join(" ")}</div>
    <div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>判断時間(業務効果の指標)</h2>
      <div>確定した請求 ${s.decided}件、AIの推奨と同じ判断 ${s.agree}件、1件あたりの平均 ${s.avg_decision_sec ?? "-"}秒</div>
      <div class="text-xs text-slate-500">詳細画面を開いてから確定するまでの時間です。手作業の基準時間と比べて、半分以下になっているかを見ます。</div></div>
    <div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><h2>評価セット候補(US-7)</h2>
      <div class="text-xs text-slate-500">AIの読み取りを人が直した記録、AIの推奨と違う判断、承認での差し戻しです。次のゴールデンセットに足す候補になります。</div>
      <table><tr><th>請求</th><th>日時</th><th>役割</th><th>操作</th><th>内容</th></tr>
      ${s.eval_candidates.map((e) => `<tr class="cursor-pointer hover:bg-indigo-50/60" data-id="${e.claim_id}"><td>${esc(e.claim_id)}</td><td>${esc(e.at)}</td><td>${esc(e.role)}</td><td>${esc(e.action)}</td>
        <td class="text-xs">${esc(JSON.stringify(e.detail))}</td></tr>`).join("") || '<tr><td colspan="5" class="text-slate-500">まだありません</td></tr>'}</table></div>`;
  main.querySelectorAll("tr[data-id]").forEach((tr) => (tr.onclick = () => (location.hash = `#/claim/${tr.dataset.id}`)));
}

function renderPolicy() {
  main.innerHTML = `<h1>架空約款(練習用)</h1><div class="bg-white border border-slate-200 rounded-xl shadow-sm px-5 py-4 mb-4"><table>
    ${Object.entries(CONFIG.clauses).map(([k, v]) => `<tr><th class="w-[80px]">${esc(k)}</th><td>${esc(v)}</td></tr>`).join("")}
  </table><div class="text-xs text-slate-500">実在の商品の条件ではありません。日数・金額の計算はこの条文どおりプログラムで行います。</div></div>`;
}

// ------------------------------------------------------------------ ルーティング
async function route() {
  clearTimeout(poll);
  const h = location.hash || "#/";
  const m = h.match(/^#\/claim\/(\w+)/);
  if (!m) timerStart = null;
  try {
    if (m) await renderClaim(m[1]);
    else if (h === "#/new") renderNew();
    else if (h === "#/stats") await renderStats();
    else if (h === "#/policy") renderPolicy();
    else await renderList();
  } catch (e) { main.innerHTML = `<div class="bg-red-50 text-red-700 rounded-lg px-3 py-2 my-2">${esc(e.message)}</div>`; }
}

// 画面の案を切り替えるリンク。今見ている画面(#以降)を保ったまま移る。
document.querySelectorAll("[data-ui]").forEach((a) => (a.onclick = () => (a.href = a.getAttribute("href").split("#")[0] + location.hash)));

(async function init() {
  CONFIG = await api("/api/config");
  $("#mode").textContent = CONFIG.mode === "mock" ? "モック(AIを呼ばない)" : `Claude: ${CONFIG.model}`;
  $("#mode").className = `${BADGE} ${CONFIG.mode === "mock" ? CHECK : INFO}`;
  $("#role").value = localStorage.getItem("role") || "査定担当";
  $("#role").onchange = () => { localStorage.setItem("role", role()); route(); };
  window.onhashchange = route;
  route();
})();
