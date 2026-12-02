# Gemini 制作指示の受け渡し（初期実装）
既存の Studio と PhotoCraft に対して、AI の自由なコマンドを直接実行せず、限定 JSON を既存ジョブ形式に変換する。新しい生成環境・モデル・MCPサーバーは作らない。CLI はネット通信や制作起動を行わない。

## イラスト
```json
{"schema":1,"request_id":"original-emblem-01","mode":"illustration","model":"obsession-illustrious-xl-v-pred-v1-1","prompt":"original geometric emblem","negative_prompt":"low quality","width":832,"height":1216,"seed":42}
```
初期版は既存のユーザー指定済み Obsession v-pred のみ対応し、v_prediction / zero_terminal_snr / guidance_rescale を設定する。1件1候補、最大90分、非掲載、txt2img のみ。実行時には既存の allowlist と jobspec を使用。未知フィールド、任意URL、auto、範囲外の解像度を拒否。300トークン上限などモデル固有条件は既存実行側で判定する。参考画像、LoRA、ControlNet/IP-Adapter はこの初期段階では扱わない。

## PhotoCraft 公開合成素材
```json
{"schema":1,"request_id":"accent-01","mode":"photocraft_fixture","color":"#5ae09d","rect":[16,12,32,24]}
```
既存 jobs/artcraft/photocraft.json を再利用し、色と楕円マスク矩形のみ変更。追加色調補正と自動品質推論は外す。64×48の合成素材限定、編集可能ファイル、PNG、保存再読込とPSD/PSB出力を既存テンプレートで維持。任意MCP操作、画像パス、実キャラの自動パーツ分割は未対応。

## 共通
```sh
python -m studio.gemini_intake request.json --out-dir jobs/drafts/example-01
```
新規フォルダに job.json と receipt.json を出力。後者には入力・ジョブSHA256、Studioの固定コミット、NOT_APPROVED、NOT_RUNを記録。既存のキュー・ArtCraftディレクトリへの自動投入は禁止。生成依頼の発行者、公開可否、モデル許可、同時枠、追加課金ゼロを人または信頼済みの管理者が確認してから既存フローへ渡す。公開リポジトリに非公開プロンプト・原画・秘密をコミットしない。別のジョブ起動権限は付与しない。

## 検証境界
単体テストを既存CIに追加。Gemini APIの実応答、モデル推論、変換したPhotoCraftジョブの実CLI実行は別途確認する。出力画像の保存・目視確認ができるまで実制作成功と扱わない。
