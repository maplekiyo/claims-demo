// 入院・手術給付金 請求デモ(React案)。APIは素のHTML案と同じ FastAPI を使う。
import { Component, useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { AppCtx } from "./ui.jsx";
import ClaimList from "./ClaimList.jsx";
import ClaimDetail from "./ClaimDetail.jsx";
import NewClaim from "./NewClaim.jsx";
import { Stats, Policy } from "./Stats.jsx";
import UiSwitcher from "./UiSwitcher.jsx";

function useHash() {
  const [hash, setHash] = useState(location.hash || "#/");
  useEffect(() => {
    const on = () => setHash(location.hash || "#/");
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export default function App() {
  const hash = useHash();
  const [config, setConfig] = useState(null);
  const [role, setRole] = useState(localStorage.getItem("role") || "査定担当");
  const [toastMsg, setToastMsg] = useState(null);
  const toastTimer = useRef(null);

  useEffect(() => { api("/api/config").then(setConfig); }, []);

  const toast = useCallback((msg) => {
    setToastMsg(msg);
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToastMsg(null), 3500);
  }, []);

  const changeRole = (r) => { localStorage.setItem("role", r); setRole(r); };

  if (!config) return null;
  const m = hash.match(/^#\/claim\/(\w+)/);
  let page;
  if (m) page = <ClaimDetail key={m[1]} id={m[1]} />;
  else if (hash === "#/new") page = <NewClaim />;
  else if (hash === "#/stats") page = <Stats />;
  else if (hash === "#/policy") page = <Policy />;
  else page = <ClaimList />;

  return (
    <AppCtx.Provider value={{ config, role, toast }}>
      <header>
        <div className="brand"><a href="#/">入院・手術給付金 請求デモ</a><span className="tag">合成データ・練習用</span></div>
        <nav>
          <a href="#/">請求一覧</a>
          <a href="#/new">新しい請求を受け付ける</a>
          <a href="#/stats">操作記録と評価セット候補</a>
          <a href="#/policy">架空約款</a>
        </nav>
        <div className="right">
          <UiSwitcher current="react" />
          <span className={`badge ${config.mode === "mock" ? "b-check" : "b-info"}`}>
            {config.mode === "mock" ? "モック(AIを呼ばない)" : `Claude: ${config.model}`}
          </span>
          <label>役割{" "}
            <select value={role} onChange={(e) => changeRole(e.target.value)}>
              {config.roles.map((r) => <option key={r}>{r}</option>)}
            </select>
          </label>
        </div>
      </header>
      <main>
        <ErrorBoundary key={hash}>{page}</ErrorBoundary>
      </main>
      {toastMsg && <div id="toast">{toastMsg}</div>}
    </AppCtx.Provider>
  );
}

// 読み込みの失敗は各画面で error として受け取る。描画中の例外だけここで拾う。
class ErrorBoundary extends Component {
  state = { error: null };
  static getDerivedStateFromError(error) { return { error }; }
  render() {
    return this.state.error ? <div className="alert">{String(this.state.error.message)}</div> : this.props.children;
  }
}
