// API呼び出しと小さな表示用の関数(素のHTML案の app.js と同じ中身)。
export async function api(path, opt = {}) {
  const res = await fetch(path, opt.body && !(opt.body instanceof FormData)
    ? { ...opt, headers: { "Content-Type": "application/json" }, body: JSON.stringify(opt.body) } : opt);
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch { /* noop */ }
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return res.json();
}

export const yen = (n) => (n == null ? "-" : n.toLocaleString("ja-JP") + "円");

export const DIAG = [
  ["patient_name", "患者氏名"], ["birth_date", "生年月日"], ["illness_name", "傷病名"], ["onset_date", "発病日"],
  ["first_visit_date", "初診日"], ["admission_date", "入院日"], ["discharge_date", "退院日"],
  ["admission_purpose", "入院の目的"], ["clinical_notes", "経過・所見"], ["hospital_name", "医療機関名"],
  ["doctor_name", "医師名"], ["issue_date", "発行日"],
];
export const REC = [
  ["patient_name", "患者氏名"], ["hospital_name", "医療機関名"], ["period_from", "診療期間(自)"],
  ["period_to", "診療期間(至)"], ["care_type", "診療区分"], ["amount", "領収金額"], ["issue_date", "発行日"],
];
export const CLAIM_MAP = { patient_name: "claimant_name", admission_date: "admission_date",
  discharge_date: "discharge_date", illness_name: "illness_name" };
