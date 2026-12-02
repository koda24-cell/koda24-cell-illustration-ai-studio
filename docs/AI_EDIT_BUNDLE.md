# AI編集画像の4ファイル受け口（2026-12-02）
既存の保護合成PR #41に依存。新しい生成モデルなし。
案件フォルダには original.png / edited.png / mask.png / edit_request.json。各PNGのSHA256をfilesに記載。画像IDはユーザーが許可したものだけ。original/edited=init、mask=mask。公開と派生公開の両方の許可が必要。未公開素材の入力はこの公開Studioでは不可。sourceは自己申告でありGemini生成の証明ではない。
```json
{"schema":1,"request_id":"reaper-costume-black-20261202","project":"kotama","character_id":"reaper_main","source":"gemini","task":"partial_edit","intent":"顔と髪を維持し衣装だけ黒系に変更","must_keep":["face","hair","pose","silhouette"],"target_parts":["costume"],"apply_guard":true,"send_to_photocraft":true,"generate_comparison":true,"generate_psd":true,"generate_psb":true,"approval":"NOT_APPROVED","publish":false,"notes":"未承認候補","files":{"original.png":"<実SHA256>","edited.png":"<実SHA256>","mask.png":"<実SHA256>"},"image_ids":{"original.png":"<登録ID>","edited.png":"<登録ID>","mask.png":"<登録ID>"},"source_commit":"<固定40桁SHA>"}
```
実値がない例は実行不可。白=編集、黒=保護、灰=境界。マスクの意味と絵柄の一致は目視判断。局所編集のみ、全体ポーズ変更は別ルート。
`python -m studio.edit_bundle prepare REQUEST_DIR NEW_OUTPUT_DIR` は許可リストとハッシュ、ClamAVを検査、原画・候補・マスクを保存し、比較/manifest/instruction.txtと固定PhotoCraftジョブを生成する。任意命令は受け付けない。既存artcraft runのstudio-handoffに渡し、`python -m studio.edit_bundle verify BUNDLE_DIR ARTCRAFT_OUTPUT` でPNG再出力・透過・可視画素の一致を検査。PSD/PSBは既存MCP処理で保存。現段階は合成済み画像1レイヤーの受け渡しで、髪や顔の独立レイヤー化ではない。
自然文はmanifest、instruction.txt、source.json、検証receiptに転記。指示の意味を自動推論する機能ではない。
リーパー試験: 原画を固定SHAで特定し、Gemini標準編集で衣装のみ変更、手動確認済みマスク、明示許可と安全検査、実データ投入。Gemini通常チャットの出力を無操作で取得する経路は未確認。追加課金不可。未公開画像・権利未確認画像は公開Actionsに送らない。
