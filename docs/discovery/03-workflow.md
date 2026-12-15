# 業務フロー(As-Is/To-Be)

## As-Is業務フロー

現状の流れは、生命保険文化センターの手引にある「連絡 → 書類の案内 → 請求 → 受理 → 支払可否の判断 → 受取」の7段階をもとに、社内の役割分担を推測で足したものです。

**現状は書類の往復と、手作業の転記・当てはめが続く**(As-Is 業務フロー · 4つの役割、不備の差し戻しが1か所)

```mermaid
flowchart LR
  subgraph claimant["請求者"]
    contact["会社へ連絡"]
    submit["書類を提出<br/>診断書を取得<br/>①⑤"]
    receive["給付金を受取<br/>または理由の通知"]
  end
  subgraph intake["受付担当"]
    guide["書類を案内"]
    check["書類を確認<br/>③"]
    defect{"不備あり?"}
  end
  subgraph assessor["査定担当"]
    transcribe["書類を読む<br/>システムに転記<br/>②"]
    assess["約款に当てはめ<br/>支払・謝絶案<br/>④⑧"]
  end
  subgraph manager["査定責任者"]
    approve["案を承認<br/>複数人で検証<br/>⑦"]
  end
  contact --> guide
  guide --> submit
  submit --> check
  check --> defect
  defect -->|"あり: 差し戻し"| submit
  defect -->|"なし"| transcribe
  transcribe --> assess
  assess --> approve
  approve -->|"支払・不支払の通知<br/>期限は約款で定める ⑥"| receive
```

丸の数字は課題リストの番号です。

書類に不備があると請求者まで差し戻され、受付からやり直しになります。読み取りと転記、約款への当てはめは人の手作業で、課題の多くがこの2か所に集まります。

## To-Be業務フロー

AIの仕事は「診断書・領収書を読み取り、請求内容と照合して不備を指摘する」と「約款への当てはめと推奨」の2か所だけで、支払の確定は査定担当、謝絶と要確認は査定責任者の承認まで人が行います。

**AIは読み取りと推奨まで、支払・謝絶は人が決める**(To-Be 業務フロー · AIの仕事は2か所、確定は人)

```mermaid
flowchart LR
  subgraph claimant["請求者"]
    submit["Webで請求<br/>書類を添付"]
    receive["給付金を受取<br/>または理由の通知"]
  end
  subgraph ai["AI(Claude)"]
    extract["診断書・領収書を読み取り<br/>請求内容と照合"]
    recommend["約款に当てはめ<br/>金額は計算式で"]
  end
  subgraph intake["受付担当"]
    check["不備を確認<br/>差し戻しは1回で"]
  end
  subgraph assessor["査定担当"]
    decide["根拠を見て判断<br/>修正理由を記録"]
  end
  subgraph manager["査定責任者"]
    approve["責任者が承認<br/>謝絶と要確認"]
  end
  submit --> extract
  extract -->|"不足を表示"| submit
  extract --> check
  check --> recommend
  recommend --> decide
  decide -->|"支払を確定"| receive
  decide -->|"謝絶・要確認"| approve
  approve -->|"承認後に通知"| receive
  classDef aiTask fill:#e8f0fe,stroke:#1a73e8,stroke-width:2px,color:#000
  class extract,recommend aiTask
```

色付きの箱がAIの仕事。AIの推奨、人の判断、修正理由はすべて記録して評価に使う。

不足書類は提出のその場で請求者に返すので、受付からの差し戻しは残った不備だけになります。支払の場合は査定担当が確定し、謝絶と要確認は査定責任者の承認を経て通知します。

Webの請求画面で入力された項目はそのまま使い、AIでは読みません。AIが読むのは病院が発行し写真やPDFで添付される診断書と領収書で、医師の記載と請求者の入力を突き合わせるためです。将来、病院から診断書がデータで届くようになれば、この読み取りは不要になります(生命保険協会の診断書様式ガイドラインもデータ連携を検討課題に挙げています)。
