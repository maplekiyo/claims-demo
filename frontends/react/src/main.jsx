import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// 見た目は素のHTML案と同じCSSを使う(React案で比べたいのは、画面の組み立て方の違い)
import "../../../app/static/style.css";
import App from "./App.jsx";

createRoot(document.getElementById("root")).render(<StrictMode><App /></StrictMode>);
