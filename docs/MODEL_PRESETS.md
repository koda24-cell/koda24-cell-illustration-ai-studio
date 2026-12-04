# モデル選択プリセット

ユーザー指定により既存 Obsession を標準として維持する。モデルを無断で切り替えない。

| 呼び出し | Checkpoint | 追加アダプター |
|---|---|---|
| 指定なし / スタンダード | obsession-illustrious-xl-v-pred-v1-1 | なし |
| 薄塗り | hassaku-xl-illustrious-v1-3-style-a | usnr-style-sdxl-illustrious-xl |

薄塗りは制作指示を作る際のキーワードであり、CLI のモデル ID そのものではない。ジョブでは checkpoint と loras を個別に指定する。モデル固有のサンプラー・prediction_type は確認してから設定し、Obsession の v-pred 設定を無条件に流用しない。

- Hassaku: Civitai version 1240288、Ikena。
- USNR: Civitai version 959419、EWIGKEIT0。公式 API の選択ファイルは LoKr 形式。LoHa と同一とはみなさない。
- 両者とも作者へのクレジットが必要（公式 API の allowNoCredit=false）。USNR の商用利用フラグに Image がないため、生成物の商用利用可とは扱わない。個人試作に限定し、商用利用前に配布条件を確認する。
- 実ダウンロード・ClamAV 検査・SHA256 照合・LoKr の実ロード・生成はそれぞれ検証記録を確認してから完了とする。
- 標準モデルの設定と成功プロンプトは変更しない。新モデルの最適設定は比較試験後に記録する。
