# 保険金請求デモ 発見段階の成果物

Dec 14, 2026 · @Koichi Hoshina

> 2026年12月15日時点のClaude Docを書き出し、項目ごとのファイルに分けたものです。業務フロー図はMermaidで描き直しています。

[FDE計画](../FDE計画.md) の段階1(発見)の成果物です。入院・手術給付金の請求業務を公開資料から整理し、成功の定義、課題、ユーザーストーリー、範囲、評価の観点、業務フロー(As-Is/To-Be)をまとめました。実在の保険会社の内部情報や個人情報は使っていません。公開資料で確かめられない点は「推測」と書いています。

## 目次

| ファイル | 中身 |
| --- | --- |
| [01-success-criteria.md](01-success-criteria.md) | 成功の定義 |
| [02-issues.md](02-issues.md) | 課題リスト |
| [03-workflow.md](03-workflow.md) | As-Is業務フロー、To-Be業務フロー(Mermaid) |
| [04-user-stories.md](04-user-stories.md) | ユーザーストーリー |
| [05-scope-and-policy.md](05-scope-and-policy.md) | デモの範囲と架空約款 |
| [policy.yaml](policy.yaml) | 架空約款の数字(機械が読む用) |
| [06-evals.md](06-evals.md) | 評価(evals)の観点、ゴールデンセットの項目 |
| [eval-targets.yaml](eval-targets.yaml) | 評価指標の目標値(機械が読む用) |
| [data/synthetic/golden.json](../../data/synthetic/golden.json) | ゴールデンセットの正解(30件) |

## 確認したいこと

- [ ] 決定済み(2026年12月14日): AIの推奨は「支払」と「要確認」の2つにし、謝絶は人だけが決める
- [ ] 手作業の基準時間は、自分で合成請求5件を手作業で査定して測る方法でよいか
- [ ] 架空約款の数字(1入院60日、手術倍率20倍・5倍、診断書省略は10日以内)でよいか

## 出典

- 公益財団法人 生命保険文化センター「[保険金・給付金の請求から受取りまでの手引](https://jili.or.jp/seikyutebiki/index.html)」と[冊子PDF](https://jili.or.jp/files/seikyutebiki/uketori_20210408.pdf)(2026年3月改訂版)
- 生命保険文化センター「[入院給付金を請求するとき、どんな手続きがいるの?](https://www.jili.or.jp/knows_learns/q_a/medical_security/419.html)」「[入院していても、入院給付金などを請求できるの?](https://www.jili.or.jp/knows_learns/q_a/medical_security/421.html)」「[保険金・給付金の受け取り](https://jili.or.jp/knows_learns/basic/receipt.html)」
- 生命保険協会「[診断書様式作成にあたってのガイドライン](https://www.mhlw.go.jp/content/10800000/000350989.pdf)」(2011年1月改正、厚生労働省掲載資料)
- 生命保険協会「[生命保険相談所の機能強化等について](https://www.fsa.go.jp/singi/singi_trouble/siryou/20060623/08.pdf)」(2006年6月、金融庁掲載資料)
- 金融庁「[顧客保護等管理態勢の確認検査用チェックリスト](https://www.fsa.go.jp/manual/manualj/hoken/07.pdf)」(保険会社向け)
- 株式会社かんぽ生命保険「[特約のご契約のしおり・約款](https://www.jp-life.japanpost.jp/products/clause/pdf/tokuyaku/202104/ty07.pdf)」(架空約款の構成の参考)
- [保険法](https://www.shugiin.go.jp/internet/itdb_housei.nsf/html/housei/16920080606056.htm) 第95条(保険給付を請求する権利は3年で時効)
