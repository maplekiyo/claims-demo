// 3案(素のHTML / React / Tailwind)を行き来するリンク。今の画面(#以降)を保ったまま移る。
const UIS = [["plain", "素のHTML", "/"], ["react", "React", "/react/"], ["tailwind", "Tailwind", "/tailwind/"]];

export default function UiSwitcher({ current }) {
  return (
    <span className="small muted">画面の案:{" "}
      {UIS.map(([k, label, path], i) => (
        <span key={k}>{i > 0 && " | "}
          {k === current ? <b>{label}</b> : <a href={path + location.hash}>{label}</a>}
        </span>
      ))}
    </span>
  );
}
