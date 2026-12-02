# 機能カタログ

状態の凡例: **✅ 実動作確認済み**（テスト/Actions ログあり） / **🟡 実装済み・未検証**（コードあり、許可モデルでの実行待ち） / **⛔ 未実装**（理由を記載）
証拠は [VERIFICATION.md](VERIFICATION.md)。モデルを使う機能は、ユーザーがモデルを指定するまで検証できません。

実行方法は共通で、ジョブ YAML の `stages`（プリミティブ操作）か `recipe`（制作目的別の定型）に書き、
`produce` ワークフロー（または `python -m studio run <job.yaml>`）で実行します。テンプレートは `jobs/templates/`。

## プリミティブ操作（op）
| 機能 | op | 必要なモデル（許可リスト） | 必要な入力 | 状態 |
|---|---|---|---|---|
| テキストから画像生成 | `txt2img` | checkpoint ＋ pipeline_config（構成ファイル） | prompt | ✅（Obsession, 約40分/枚） |
| 参考画像からの生成 | `img2img` | 同上 | `init`（images:/stage:/run:）, `denoise` | ✅（約20分。denoise 0.45 では色変更が弱い） |
| 既存イラストの編集 | `img2img` / `inpaint` | 同上 | `init` ＋ prompt | 🟡 |
| 部分修正 Inpaint | `inpaint` | 同上（inpaint 専用 checkpoint があれば望ましい） | `init`, `mask`（`{rect:[x,y,w,h]}` 比率 or images:） | ✅（約13分） |
| 描画範囲の拡張 Outpaint | `outpaint` | 同上 | `init`, `outpaint:{left,top,right,bottom}`(px) | ✅（約58分） |
| 高解像度化（モデル不要） | `upscale` | なし（Lanczos） | `init`, `scale` | ✅ |
| 高解像度化（Hires 再描画） | `hires_upscale` | checkpoint | `init`, `scale`, `denoise`≈0.3 | 🟡 |
| 高解像度化（専用モデル） | `upscale_model` | upscaler（ESRGAN系 safetensors, spandrel） | `init`, `upscaler` | 🟡 |
| 背景透過 | `remove_bg` | なし（外周連結の単色背景キー） | `init`, `tolerance` | ✅（実イラストで確認。白縁・接地影が残る） |
| 背景の変更 | `replace_bg` | なし（合成）/ 新背景生成時は checkpoint | `init`(透過画像), `background` | ✅（合成部分） |
| 線画の抽出 | `lineart_extract` | なし（XDoG） | `init` | ✅ |
| ControlNet 入力作成 | `control_from` / `controlnet.preprocess` | なし（canny / lineart） | 画像 | ✅ |
| LoRA による絵柄調整 | 各生成 op の `loras:[{id,weight}]` | lora / lycoris | — | 🟡（LyCORIS は diffusers 対応範囲のみ） |
| Embedding | `embeddings:[id]` | embedding | — | 🟡 |
| VAE 差し替え | `vae: id` | vae | — | 🟡 |
| ControlNet 構図・ポーズ制御 | `controlnet:{id,image,scale,preprocess}` | controlnet（＋単一ファイルなら `config_entry`） | 制御画像（role: control） | 🟡 |
| IP-Adapter 参考特徴反映 | `ip_adapter:{id,image_encoder,image,scale}` | ip_adapter ＋ image_encoder | 参考画像（role: reference） | 🟡 |
| 複数候補の生成 | `limits.candidates_per_round` | — | — | ✅（Obsession で確認） |

## 制作目的別レシピ（recipe.type）
| 機能 | type | 展開されるステージ | 追加で使うと良いモデル | 状態 |
|---|---|---|---|---|
| キャラクター立ち絵 | `character_standing` | txt2img →（hires）→ 背景透過 | — | 🟡 |
| 表情差分 | `expression_variants` | 顔矩形を inpaint（同一seed・一貫性評価） | inpaint 向け checkpoint | ✅（同等ステージで実機確認） |
| 衣装差分 | `outfit_variants` | 体の矩形を inpaint | — | 🟡 |
| ポーズ差分 | `pose_variants` | ControlNet あり: 制御画像で txt2img(+IP-Adapter) / なし: img2img（自由度低） | controlnet(openpose 等), ip_adapter | 🟡 |
| キャラクター三面図 | `turnaround` | 横長 txt2img（＋三面図テンプレの ControlNet） | controlnet | 🟡（モデル依存が大きい） |
| 線画の生成 | `lineart` | 線画プロンプトで txt2img → XDoG 整形 | 線画 LoRA | 🟡 |
| 線画からの着彩 | `colorize` | ControlNet(lineart) txt2img / なし: img2img | controlnet(lineart) | 🟡 |
| 背景イラスト | `background` | 横長 txt2img（no humans） | 背景向け checkpoint/LoRA | 🟡 |
| イベントスチル | `event_still` | 横長 txt2img（＋IP-Adapter でキャラ参照） | ip_adapter | 🟡 |
| 背景差し替え | `replace_background` | 透過 → 既存背景 or 新規背景と合成 | — | 🟡（合成は ✅） |

## 長時間制作・自動改善（session）
| 機能 | 状態 |
|---|---|
| 制作計画の作成（`plan.md`） | ✅ |
| 複数候補 → 評価 → ベスト選択 | ✅ |
| 参考画像との比較評価 | ✅ |
| プロンプト改善（ルール表 `config/improvement_rules.yaml` のタグのみ追加/削除） | ✅ |
| パラメータ調整（cfg / steps / denoise を範囲内で） | ✅ |
| 修正・再生成、改善前後の比較画像 | ✅ |
| 良好な候補の保存（`best.png`）・途中保存（studio-runs へ push）・中断後の再開 | ✅（再開はテスト、push は Actions で確認） |
| エラー原因の分析（`errors.jsonl`）・最大3回の復旧（OOM時は解像度縮小） | ✅ |
| 停止条件: 目標到達 / 改善停滞 / 上限ラウンド / 時間予算（≤345分） | ✅ |

## 評価（studio/evaluate.py）
| 観点 | 方法 | 状態 |
|---|---|---|
| 参考画像との類似性 | SSIM(128px)＋dHash | ✅ |
| 色彩 / 明度・彩度 | 色ヒストグラム重なり / 平均・分散 | ✅ |
| 線画 | エッジ密度・強度 | ✅（線の美しさは判定不可） |
| 陰影 | 明度ヒストグラム | ✅（光源の正しさは判定不可） |
| 構図 | 視覚的重心 | ✅（主題認識なし） |
| 画像の破綻 | 空白・白飛び・高周波ノイズの兆候 | ✅（手指・人体の破綻は検出不可） |
| キャラクターの一貫性 | 差分元との配色の近さ（代理指標） | ✅（顔の同一性は不可） |
| 絵柄・塗り方（意味的） | 許可済み CLIP 系評価モデル | ⛔ 評価モデル未指定（コード側は差し込み口のみ） |
| ポーズ・人体のバランス | 姿勢推定モデルが必要 | ⛔ 評価モデル未指定（「評価不能」と記録） |
| 改善前後の品質比較 | 指標差分（`vs_first`） | ✅ |

全指標に「根拠」と「限界」を記録し、数値だけで美術的完成度を断定しません。最終判断はユーザー。

## 実行基盤（共通 Docker）
| 機能 | 状態 |
|---|---|
| 共通イメージ（GHCR, digest 固定・Public）で実行、毎回の pip 不要 | ✅ |
| プッシュ起動（`jobs/queue/*.yaml`）/ 手動起動（`produce`）/ 再利用ワークフロー（`studio-run`） | ✅ |
| モデルキャッシュ（必要モデルの SHA256 集合キー）・復元後の SHA256 全量照合・未取得時のみ ClamAV 取得 | ✅（キャッシュ時）／ 🟡 イメージ内での新規取得はゲートのみ確認（EICAR） |
| 同一ジョブ内のモデル再利用（生成・Inpaint・img2img・Outpaint で読込1回） | ✅ |
| 時間切れ時の自動引き継ぎ（resume 付き produce 起動, 最大 `max_chain` 回） | ✅ |
| 計時（準備・取得・復元・検査・読込・1枚目・2枚目以降・保存）を記録しサイト表示 | ✅ |
| 成果物からの studio-runs 復元（`recover-artifact`） | ✅ |
| 旧方式（毎回 pip）`produce-native` | ✅（互換用） |

## 未採用・代替
- **Stable Diffusion WebUI（A1111/Forge）**: 起動時に既定モデルを自動ダウンロードする挙動があり許可リスト制と衝突、かつ GUI 前提で Actions 向きでないため、**同等機能を Diffusers の CLI 実装で代替**。
- **Stability Matrix**: GUI のモデル管理ツール。**許可リスト＋台帳＋取得/検査/キャッシュ（`studio` CLI）で代替**。
- **Flux / SD3 系**: CPU で 1 枚に数十分〜以上かかり実用外のため未対応。

## ArtCraft（PhotoCraft・VectorCraft）
- ✅ 公開テストジョブで公式ヘッドレス MCP 編集、ネイティブ形式の再読み込みと PNG・SVG 出力を確認。ジョブ、操作例、検証範囲は [ARTCRAFT.md](ARTCRAFT.md)。

- 🟡 ArtCraftの途中PNGとレイヤー・パス情報による色・位置の反復改善、保護領域を守るロールバック、形式別の再読み込み、公開Studioランの受け渡し。検証結果は [VERIFICATION.md](VERIFICATION.md)。

- 参考画像の指定範囲から目標色を作成し、途中画像との色差とSSIMを記録。VectorCraftは対象パスの線幅修正を含めて評価と再出力を実行。

## 品質優先キャラクター制作（初期CI成功・実画像未検証）
- `quality_character`: 生成 → 指定マスクの Inpaint → 任意 img2img → 任意 Hires → 任意透過。各段階を保持。ControlNet/IP-Adapter は許可済みモデルと参照を明示した場合のみ使用。
- 自動人体判定・マスク推定・意味的評価・PhotoCraftとの全工程統合は未実装。詳細は [QUALITY_PIPELINE.md](QUALITY_PIPELINE.md)。

- `pose_reference`: 自作3D関節データから骨格PNG・座標JSONを作成するモデル不要ステージ。正投影/透視投影、3ポーズ、任意関節座標。CI成功、ControlNetへの実入力と人体メッシュは未検証。 

- ControlNet/IP-Adapter の依存モデル事前検査・キャッシュ対象追加、非公開参照の派生扱いを強化（新CI待ち）。
- `evaluation.vision_review`：既登録SmolVLM2による任意の5項目の参考評価。低差は不明。自動採否・姿勢推定・顔同一性判定ではない。実モデル未検証。

- `quality_select` / `guard_repairs`: 指定マスク外の保護、統計的悪化時に原画像を保持、判断履歴の表示（CI待ち）。視覚AIの参考評価も確認サイトに表示する。意味的改善を保証しない。

## 生成中断診断（実装・検証待ち）
- ホスト側の数値メモリ監視、開始/5分毎/終了の独立診断チェックポイント、Docker終了状態（OOMKilled）、初回候補前state保存。失敗時もログに依存しない。ランナー全損の最終瞬間までは保証しない。詳細 ERROR_RUNBOOK.md。

## SDXL 長文プロンプト（統合候補）
- 既存モデル・Dockerを維持し正負最大300内容トークンを分割。V7/V8/神官で実生成成功済み。進捗はstderr、JSON stdoutと分離。絵柄はユーザーが目視確認。PR #32 と実制作ブランチの修正を取り込む。
## 品質優先メモリ復旧（検証待ち）
- 固定seed単一txt2imgでOOM/強制終了時のみ新規プロセスを最大3回（ジョブ指定上限）。同条件→attention slicing→縮小。診断と別run_idを保持。無料ランナー・時間予算を維持。

## AI標準画像編集の精密補助（PR #41 / 合成実証）
- `studio.edit_guard` はGemini/GPTの編集候補を同一キャンバスのRGBA原画へマスク合成。CI run 46796749513で79テスト合格、保護48631画素の変更0、候補の範囲外774画素を遮断。詳細 [AI_EDIT_GUARD.md](AI_EDIT_GUARD.md)。実画像受け渡しとPhotoCraftレイヤー接続は未検証。自動適用せず用途に応じ選択。
