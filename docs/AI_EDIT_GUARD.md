# AI画像編集の保護・精密補助（2026-12-02）
GeminiやGPTの標準画像編集を置き換えない。既存のquality_gateはRGB統計修正、今回はそのマスク保護の考え方を透過RGBAと外部編集候補に拡張。既存Pillow/NumPy、imageops.side_by_side、許可リスト、ClamAVを再利用。新モデル・有料APIなし。

## 選択肢
- 全体構図・ポーズ・大胆な変更はGemini/GPTの標準編集をそのまま使う。今回の保護合成は強制しない。
- 同じキャンバスで局所修正する場合に原画、編集候補、白=変更/黒=保護のLマスクを用意する。中間値は半透明境界用。透過境界はpremultiplied alphaで補間し、黒領域は隠れたRGBを含め完全一致。全体変更・空マスク・サイズ違いは拒否。自動位置合わせはしない。
- マスク作成、編集可能レイヤー、PSD/PSB出力は既存PhotoCraftを補助として選ぶ。自動分割、隠れ領域の補完、Geminiからの直接画像転送、PhotoCraftへの本機能の自動接続は未実証。

## 実行
```sh
python -m studio.edit_guard --fixture --output ci-edit-guard
python -m studio.edit_guard --image-ids original-id edited-id mask-id --output reviews/revision-01
```
後者は明示許可済み登録画像のみ（original/edited: init、mask: mask、public_ok=true）。現在のallowlist/images.yamlは空なので外部実画像経路は入力登録・確認待ち。未公開画像は公開repoに保存しない。暗号化画像は本入口未対応。入力はSHA256照合・ClamAV検査後にデコードし、出力も隔離先でスキャン。PNGのRGB/RGBAとLマスク、単一フレーム、最大約4MP/32MiB、同一キャンバス。ICC・EXIF等がある場合は明示的な正規化が必要。自動公開・正式採用なし。

## 成果物
original.png / edited.png / mask.png は原本バイト保存。candidate.png / changes.png / comparison.png / manifest.json を新しいフォルダへ出力。変更許可領域の差分は橙、候補で保護領域に生じた変更は赤。黒マスク外の変更画素数0を検証。元画像・候補・マスクの全SHA256を残し、再編集は別のrevisionフォルダ。レイヤー付きPSDは出力しない。画素一致は絵柄や自然な境界の保証ではない。NOT_APPROVED。

## 検証
既存CIに4テストと合成fixture出力を追加。実際の人物原画やGemini編集画像は使っていない。CI成功と成果物を確認後、検証記録を追記する。実画像の許可・直接受け渡し、色管理、レイヤー分割は次の工程。

## 実証結果（2026-12-02）
- CI [run 46796749513](https://github.com/koda24-cell/koda24-cell-illustration-ai-studio/actions/runs/46796749513), source c25cca95ad6d621a22954f18a44d7e33cae3be0c, completed/success。79件の既存＋新規テスト合格。ClamAVゲートもCI成功。合成画像そのものは外部ダウンロードなしで自作生成。
- ZIP artifact 15564413304, 1438306 bytes, SHA256 b4879c936d1e2328da5f9e7d35f86e0b9de718a9ab84ed258912713d803c60da。実取得してZIP CRC・6PNGのSHA256・実画素を照合。比較画像の目視確認も実施。作業環境の独立ClamAV再スキャンは未実施。
- 256x256、保護48631画素、保護領域変更0、元候補の保護領域変更774画素を遮断、許可領域16905画素変更。白マスクの画素は編集候補と完全一致、黒マスクは元RGBAと完全一致。ソフトマスクは単体テストで確認（合成デモはハードマスク）。
- 技術fixtureの出力はArtifact（2026-12-16期限）。恒久PNG保存・サイト掲載は未実施。ソースと以下のSHA台帳を保存、再生成可能。実Gemini画像の直接転送・登録画像での実運用・PSDレイヤー変換は未検証。未承認。
