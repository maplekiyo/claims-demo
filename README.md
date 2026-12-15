# 入院・手術給付金 請求デモ(FDE 試作段階)

OpenAIのFDEの進め方(発見 → 試作 → 検証 → 本番化 → 拡大)の「試作」段階の成果物です。
受付 → 書類の読み取り → 不備チェック → 査定支援 → 人の確定、の一連の流れを画面で通せます。

- データはすべて架空です(合成した契約30件、請求30件、診断書・領収書の画像、架空約款)。実在の人や病院の情報は入っていません。
- AIの推奨は「支払」か「要確認」の2つだけです。謝絶は人(査定担当が決め、査定責任者が承認)だけが決めます。
- AIは添付の診断書・領収書だけを読みます。契約者がWebに入力した値はAIに渡さず、プログラムが書類の読み取り結果と照合します。
- 日数・金額・日付の比較はプログラムが計算します。AIは計算しません。

## 1. 準備(初回だけ)

Python 3.11 以上が必要です。

```bash
cd claims-demo
python3 -m venv .venv
source .venv/bin/activate          # Windows は .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # 中身は .env.example のコメントを参照
```

### Claude APIの認証

```bash
ant auth login   # or set ANTHROPIC_API_KEY
```

`ant auth login` はブラウザでClaude Console(claude.aiとは別のアカウント)にサインインするだけで、APIキーを作らずに使えます。
APIキーを使う場合は `.env` の `ANTHROPIC_API_KEY=` に入れてください。どちらの場合も、キーやトークンをチャットに貼らないでください。

Claude Codeの中から試す場合の注意: Claude Codeが自分の `/login` の期限切れを知らせてきたら、先に `/login` をやり直してください。
そのまま進めると、Claude Codeがこのサインインに切り替わり、それまでの会話がConsoleの組織に送られて課金されることがあります。

APIキーがなくても、`.env` で `AI_MODE=mock` にすれば画面とロジックを無料で試せます(AIの出力の代わりに合成データの正解値を使います)。

## 2. 起動

```bash
uvicorn app.main:app --reload --port 8000
```

ブラウザで http://localhost:8000 を開きます。初回起動時に合成データ30件が「受付済」で入ります。
画面右上の「役割」で、受付担当・査定担当・査定責任者を切り替えます(ログインはありません)。

画面は3案あります。どれも同じAPIを使い、右上の「画面の案」で行き来できます。比べ方は [docs/prototype/ui-comparison.md](docs/prototype/ui-comparison.md) にあります。

| 案 | URL |
|---|---|
| 素のHTML(試作の画面) | http://localhost:8000/ |
| React | http://localhost:8000/react/ |
| Tailwind(素のHTML + Tailwind) | http://localhost:8000/tailwind/ |

React案とTailwind案はビルド済みのファイルが入っているので、見るだけなら Node.js はいりません。画面のコードを直したときのビルドの仕方は比較のページにあります。

## 3. 試し方(ユーザーストーリーとの対応)

| 試すこと | 操作 | ストーリー |
|---|---|---|
| 送信前の不足書類チェック | 「新しい請求を受け付ける」で、入院日・退院日・手術・添付を変えてみる | US-1 |
| 書類の読み取りと照合 | 一覧で請求を開き「AIで確認する」。左に書類、右に読み取り値と根拠の文字、請求との違い(赤) | US-3 |
| 不備の差し戻し | 役割を受付担当にして C013〜C020 を開き、案内の下書きを直して「差し戻す」 | US-2 |
| 読み取り値の修正 | 査定担当で値を直して「直した値で計算し直す」 | US-4 |
| 推奨と根拠、計算式 | 「AIの推奨と根拠」「支払額の計算」「AIによる約款の当てはめ」 | US-5 |
| 確定と承認 | 査定担当で支払か謝絶を確定 → 要確認・謝絶・30万円以上は査定責任者の承認へ | US-6, US-8 |
| 評価セット候補と判断時間 | 「操作記録と評価セット候補」 | US-7 |

合成データの中身(正常12件、不備8件、謝絶相当5件、判断困難5件)は一覧の右端に出ます。
査定担当役が受付から確定まで1件通すのが、試作段階の完了条件の1つです。

Claudeモードでは、1件ごとに読み取りと当てはめの2回APIを呼びます。結果は `var/ai_cache/` に保存し、同じ書類なら2回目からは呼びません(「AIで確認し直す」で呼び直せます)。プロンプト、スキーマ、約款の文、モデル、effort のどれかを変えると、キャッシュは使われずに呼び直します。
リクエストにはサーバー側のフォールバック(`fallbacks: "default"`)を付けています。Claudeが安全上の理由で応答を断った場合に、別のモデルで自動的にやり直す設定です。不要なら `app/ai.py` の `_call` から外してください。

## 4. 評価とエラー分析

```bash
python -m evals.run_eval              # 30件をClaudeで処理して、正解と比べる
python -m evals.run_eval --mode mock  # 無料。プログラムのロジックだけを確かめる(全指標100%になるはず)
python -m evals.run_eval --only C014 C027 --force   # 一部をキャッシュを使わずにやり直す
python -m evals.run_eval --replay evals/results/<日時>-claude.json   # 保存したAI出力でプログラム側の直しだけ確かめる(Claudeを呼ばない)
```

結果は `evals/report.md`(指標と失敗一覧)と `evals/results/`(全出力のJSON)に出ます。
試作段階の完了条件「最初の出力のエラー分析」は、Claudeモードで1回回したあと、`report.md` の失敗一覧を全件目で見て、
右端の「人の分類」の列に失敗の型(読み違い、不備の見逃し、約款の当てはめ違い、根拠の取り違え、計算違い、その他)を書き込むことです。
目標値は発見段階で決めたもの(抽出95%、不備の再現率95%・適合率80%、推奨一致90%、金額一致98%、重大エラー0件)です。
根拠の正しさのLLM採点は、まだ入れていません(検証段階で追加する予定)。

### GitHub Actions で回す

`.github/workflows/eval.yml` が、Claude での評価を GitHub 上で回します。
認証は、リポジトリにキーを置かない一時トークン方式(Workload Identity Federation)を使います。最初に一度だけ次を設定してください。

1. Claude Console の Workload identity で「Connect workload」から GitHub Actions を選び、連携を作ります。対象はこのリポジトリのブランチへの push に絞ります(例: `repo:maplekiyo/claims-demo:ref:refs/heads/`)。
2. 表示されたIDを `.github/workflows/eval.yml` の env に既定値として書きます(このリポジトリの連携のIDは記入済み。秘密情報ではありません)。別の連携を使うときは、Settings > Secrets and variables > Actions の **Variables** に `ANTHROPIC_FEDERATION_RULE_ID`、`ANTHROPIC_ORGANIZATION_ID`、`ANTHROPIC_SERVICE_ACCOUNT_ID`、`ANTHROPIC_WORKSPACE_ID` を登録すると、そちらが優先されます。

GitHub の一時トークンは約5分で切れるので、評価のあいだワークフローが2分おきに取り直します。連携のIDを空にして Secrets に `ANTHROPIC_API_KEY` を登録すると、代わりにそのキーを使います。費用は連携先のワークスペース(またはキー)にかかります。

- `app/`、`data/`、`evals/run_eval.py` などを変えるコミットを push すると回ります。回したくないときはコミットメッセージに `[skip eval]` を入れます。
- このファイルが main にあれば、Actions 画面の「Run workflow」から手でも回せます(一部の請求だけも可)。
- 結果は実行画面の Summary に出て、`report.md` と全出力の JSON は成果物(artifact)として30日残ります。
- 評価のモデルは、費用を抑えるため既定で Haiku 5.5(`claude-haiku-5-5`)です。Variables に `CLAIMS_AI_MODEL` を登録すると変えられます(例: `claude-opus-5-5`)。手元で回すときの既定は Opus 5.5 のままです。
- プルリクエストでは動きません。

## 5. ファイルの構成

```
app/
  main.py      画面とAPI(FastAPI)
  pipeline.py  1件の処理: 読み取り → 照合と不備 → 当てはめ → 計算と推奨
  ai.py        Claude API(読み取りと当てはめのプロンプト、出力のJSONスキーマ)
  mock_ai.py   モック(合成データの正解を返す)
  policy.py    架空約款と、日数・金額の計算
  db.py        SQLite(var/app.db)と添付ファイル(var/files/)
  static/      画面1: 素のHTML/CSS/JavaScript(ビルド不要)
  static_react/     画面2: React案のビルド結果(元は frontends/react/)
  static_tailwind/  画面3: Tailwind案(CSSの元は frontends/tailwind/)
frontends/
  react/       React案のソース(Vite)
  tailwind/    Tailwind案のCSSのビルド設定
data/
  scenarios.py 合成データの台本(30件と正解)
  generate.py  台本から書類画像とゴールデンセットを作る: python data/generate.py
  synthetic/   作ったデータ(contracts.json、claims/、golden.json)
evals/
  run_eval.py  評価スクリプト
  report.md    最新の評価レポート
docs/
  FDE計画.md   FDE計画(Claude Docの書き出し)
  discovery/   段階1 発見の成果物(目次は discovery/README.md)
  prototype/   段階2 試作の資料(試用メモ trial-notes.md など)
  validation/  段階3 検証の資料
```

データを最初からやり直すときは、一覧の「データを初期状態に戻す」を押します(AIのキャッシュは残ります)。

## 6. 技術の選び方

Python(FastAPI)と、ビルドのいらない素のHTML/JavaScriptにしました。
合成データの生成、評価スクリプト、Webアプリを同じ言語で書けて、試作段階で一番手早く直せるためです。
本番化の段階で画面を作り直す場合も、`pipeline.py` と `policy.py`、評価の仕組みはそのまま使えます。
