# 品質優先イラスト制作・人体参照の統合計画

2026-11-30。追加イラスト生成なし。全機能を毎回強制せず、用途に応じて選ぶ。1枚1ジョブ、無料標準ランナー、既存作品の保全を維持。

## 実装した入口
`quality_character` レシピとテンプレート。既存 Obsession、統計評価、最大2ラウンドの改善設定を再利用。指定済みマスクだけ部分修正し、必要に応じ全体の低denoise再描画、高解像度再描画、透過へ進む。各ステージの成果物を保持する。品質の自動合格や修正前より改善したことを保証しない。テスト追加済み、CI・実機未確認。

## 人体・ポーズ・画角
- POSEMANIACS: https://www.posemaniacs.com/terms-of-use 第12条。閲覧・模写用途と自動アクセス・データ取得は別。自動収集、3Dモデル取得、スクリーンショットのAI入力・再配布は許諾確認なしに実施しない。公式CLIP STUDIO連携は別の許可経路。人間の参考閲覧に限定。
- 自動参照候補: MakeHuman/MPFB の CC0 コア素材・CC0明記のポーズパック（https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md / https://static.makehumancommunity.org/assets/assetpacks/index.html）。ソフトと素材のライセンスを区別し、各素材の権利・版・ハッシュを確認後に明示承認・安全検査。未取得。
- Blenderで独立した人体リグ、骨格、関節、重心、手の位置、カメラ方位・仰角・焦点距離・投影方法を管理。将来は骨格座標、深度、輪郭を出力し、ControlNetに渡す。三面図では同じリグ・姿勢・正投影・倍率で正面/側面/背面を別ジョブで生成、後で合成。人体参照そのものを完成図に混ぜない。未実装。

## 残る機能と検証
| 機能 | 状態 | 次の条件 |
|---|---|---|
| Inpaint / img2img / 統計改善 | 個別の実機実績あり、統合レシピ追加 | CI、既存画像で目視評価 |
| Hires | コードあり | CPU時間・メモリ・品質検証 |
| ControlNet | 接続コードあり | SDXL対応モデル・構成の明示指定、ライセンスとSHA256検証 |
| IP-Adapter | 接続コードあり | SDXL対応モデルと画像エンコーダの明示指定・検証 |
| SmolVLM2 | ArtCraft用許可リスト登録済み | 生成工程へ接続、指示一致・人体・顔の評価精度検証 |
| 自動マスク・人体判定 | 未実装 | 評価の誤判定対策、保護範囲、最大修正回数、悪化時復元 |
| PhotoCraft | 基本操作と既存成果物受け渡しあり | 本番キャラクター向け仕上げ・比較と保護領域検証 |
| LoRA/専用アップスケーラ | 接続コードあり | モデル明示指定・検証 |

候補（登録・取得していない）: https://huggingface.co/xinsir/controlnet-openpose-sdxl-1.0 と https://huggingface.co/h94/IP-Adapter 。モデル・エンコーダ等の個別許可が必要。既存の許可リスト・無料枠ガードは変更しない。

## 第1段階: 独自3D骨格・カメラ投影（コード追加、CI待ち）
外部データを取得せず、18関節の3D座標、neutral/reach/guard、個別関節座標、正投影/透視投影、方位角・仰角・焦点距離・注視点を指定できる `pose_reference` ステージを追加。PNG骨格ガイドと pose.json を保存する。三方向は同じ正投影倍率を維持。OpenPose body-18に合わせた順序の簡易ガイドであり、筋肉、手指、人体衝突、一般的な遮蔽処理、Blenderリグ、ControlNet実推論は未検証/未実装。外部モデルの許可リスト登録は行っていない。

```yaml
# 単独確認: AIモデルなし。jobs/templates 等に保管し自動起動させない。
stages:
  - name: pose_guide
    op: pose_reference
    pose: {preset: reach}
    camera: {azimuth: 35, elevation: -15, projection: perspective, focal_mm: 50}
    width: 768
    height: 1024
```
品質レシピの pose_reference オプションは、明示したControlNetがある時だけ生成前に同じ骨格ステージを挿入し、stage:pose_guide を入力にする。実モデル未登録時は従来の許可リストで停止する。今回のCIは合成骨格・単体テストのみで、追加イラスト生成なし。

## 第2・3段階（接続と評価の基盤、実モデル未検証）
ControlNet の単一ファイル用構成と IP-Adapter の画像エンコーダを生成前に許可リスト検査し、取得対象へ含める。非公開のIP-Adapter参照は派生物扱いにする。外部モデル追加なし。
登録済み SmolVLM2 の任意評価を生成候補メタデータへ追加。モデルは検査済みローカルファイルからのみ読込。人体・ポーズ・キャラ特徴・構図・仕上げの指定項目を三択で評価、低い選択差は uncertain。評価値は候補順位・合否・自動修正へまだ使わない。失敗時は unavailable を記録し生成済み画像は保持。CIでは模擬評価のみ、実CPU推論・精度検証は未実施。

```yaml
evaluation:
  vision_review:
    model: smolvlm2-500m-artcraft
    checks: [anatomy, pose, character, composition, finish]
    min_logit_margin: 1.0
```

## 第4段階: 修正結果の保護と比較
任意の `recipe.guard_repairs: true` で Inpaint と img2img の後に quality_select を挿入。部分修正は指定マスク外の画素を元絵から復元し、同一の統計指標で悪化があれば元絵に戻す。同点は採用候補として残す（意味的な改善は保証しない）。生成候補は消さず、評価と判断理由をサイトに表示。Hiresはサイズが異なるため対象外。視覚AIの結果から修正領域を自動推定する機能は未実装。CI・実画像検証待ち。

## 2026-11-30 追加モデルの明示許可
OpenPose xinsir (Apache-2.0)、Diffusers Depth/Canny small (OpenRAIL++、用途制限あり)、h94 IP-Adapter Plus SDXL ViT-Hと同repo ViT-H encoder (Apache-2.0表示、上流条件も適用)を選定。公開HFの固定コミット・LFS SHA256・JSONの実測ハッシュを一度だけ登録下書きにし、既存のClamAV/ハッシュ取得ゲートで実ファイルを検証する。メタデータ作成と実モデル取得は別工程。pickle重みは使用しない。既存モデルは保持。必要モデルだけを検証し、実際のキャッシュ容量が9GiBを超える場合は保存しない。実推論と同時利用のメモリ確認は別途必要。新規イラスト生成は起動しない。

## 用途別制御プロファイル（CI待ち）
`recipe.type: quality_character` の `conditioning` に mode: none / pose / depth / outline / pose_depth を指定。必要なモデルだけロード。pose/depthはguideから生成するか、個別の許可済み制御画像を指定。outline_imageは輪郭抽出（既成マップの場合outline_is_map:true）。character_refを指定した時だけIP-AdapterとViT-Hを利用。pose_depthは最大2 ControlNet、強度と制御終了比率を個別設定。CPUの負荷が高いので初期値は一つの制御推奨。深度は3D関節を覆う球のレイ交差による簡易人体代理形状であり、筋肉や衣装の正確な深度ではない。外部の深度画像も使用可。基準値は調整用、最適値ではない。実モデル推論・複合動作は別途検証。参照画像の許可登録は従来通り。

## 実検査とCPUスモークテスト
取得run 46367475583はDepth/Canny/IP-Adapter本体の安全検査成功、OpenPoseおよびViT-H重みは ClamAV MaxFileSize（ウイルス判定とは区別、未合格）で失敗。SHA256は一致したが使用禁止を維持。閾値を1GiBに下げ全分割片を検査し再試験する。専用Actionsは5モードをmax-parallel 2で、許可済みモデルだけ取得・検査後、256px/2stepのCPU推論と出力の数値検査を行う。素材として生成/保存せず、レポートのみ一時保存。実用解像度、美術品質、複合IP+ControlNetは別検証。無料キャッシュを圧迫するため検査ジョブはキャッシュを書き込まない。

## CPU検証の復旧
run 46369092650の5件はClamAV更新後のDocker再起動で古い定義に戻り停止。更新と取得検査を同じコンテナに統合。定義の鮮度制限・全分割検査・SHA256照合は維持。再試験は同じ5モード、最大2並列。

## 再検証結果と残り2件の復旧
run 46371598033: 全5追加モデルの安全検査成功。OpenPose / Depth / Canny は256px・2stepのCPU推論成功。IP-AdapterはSlicedAttnProcessorのslice_size引数不足で停止したため、IP-Adapter使用時はSDPA（attention_slicing=false）に切替。複合pose_depthは推論中に停止し、ログと成果物が取得できず原因は未確定。192pxに下げ、終了コードとメモリ情報を記録して再検証。既成功3モードは再実行しない。複合制御は実用検証完了まで試験扱い。