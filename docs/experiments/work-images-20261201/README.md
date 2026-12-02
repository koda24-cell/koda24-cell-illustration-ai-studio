# WorkとBlenderを使った画像生成実証（2026-12-01）

公開可能な検証専用キャラクターを使用。ゲーム素材への採用は未承認。既存素材・モデル・設定は変更しない。

- Blender 4.3.2（Workのローカル環境）で関節付きの人体マネキンを組み、64mmの斜め前カメラで512×512のポーズPNGをレンダー。カメラと同じ視点からレイキャストした256×256の深度PNGも作成。既設のActions用Blender 5.3 Dockerの今回の実行は未確認。
- Pillowで作った原画、Blenderのポーズ画像、深度画像の3点をWorkの標準画像生成に同時に渡し、1254×1254のRGB PNGを1枚生成。従量課金API・有料ランナーなし。Pillow 13.0.0でデコード、形式・寸法・画素の範囲を検査し、比較画像とSHA256台帳を生成。
- 目視結果。白髪、青緑のケープ、オレンジの襟、金色の菱形の留め具を保持。画面右の挙手、画面左へ下げた腕、右手前の足を再現。生成では胴体が資料より正面寄りで、上げた肘は外に張らず、足の間隔が狭い。再制作する場合の指示は「胴体を三四分角へ戻し、画面右の肘を肩の外へ出し、左右の足の間隔を広げる」。今回の生成は1枚に限定。深度画像単独の寄与と再生成の改善効果は未検証。
- GitHub → CodexのPRレビューは[PR #32の応答](https://github.com/koda24-cell/koda24-cell-illustration-ai-studio/pull/32#issuecomment-7306589889)で実証済み。対象はコミット `7c16479248`。Actionsランナー内でのCodex呼び出しは別経路で、[公式Action](https://learn.chatgpt.com/docs/github-action)のAPIキー利用は今回対象外。
- GitHub → Workの公式PRイベント設定の作成に成功。このPRの実行結果を追記予定。公式の対象はPRイベント。Actions完了イベントからの直接起動とWorkタスク内の画像生成は未確認。 [OpenAI公式手順](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt)
- GitHub Actions → 標準ChatGPT画像生成の公開された直接呼出方法は確認できず。別請求の[画像API](https://developers.openai.com/api/docs/guides/images-vision)は使用していない。
- ControlNetのCanny・Lineart前処理は既存カタログで検証済み。OpenPose・Depth・Canny・Lineartによるモデル制御、IP-Adapterでの参照保持は今回未検証。チャット画像入力からこれらのパラメータは設定していない。Obsession Illustrious XL v-pred v1.1の無料CPU生成は既存実績。今回の生成とは別経路。ArtCraft（PhotoCraft・VectorCraft）は既設の検証経路あり。今回は出力に編集が不要で、画像処理はPillowのみ。
- 参照した各リポジトリ。イラスト制作 main `ba800100f81fb1faefa3cd3d01a4354a679a02bb` のAGENTSと機能・検証・ArtCraft・保存資料、コタマ development `ffe8b950197f81c478b9d2faeb7a582f5d936e7c` のAGENTSと3D実行・承認・ツール共有資料、3D制作 mainのAGENTSとHandoff・ツール・素材台帳、2D制作 mainのREADMEと `feature/animation-toolkit-phase1` のAGENTS・WORKFLOW・TOOLS・HANDOFF。2D mainでAGENTSと機能カタログ取得は404、関連ブランチで補完。アニメーション制作は実施していない。

## 再現

このディレクトリで実行。

```sh
blender -b -t 4 --python-exit-code 1 --python render_pose.py -- "$PWD"
python make_reference.py
```

Work標準画像生成の参照として `design.png`、`pose.png`、`depth.png` を指定し、`prompt.txt` の制作指示を渡す。生成は確率的であり、同じ画像の再現性は未検証。入力・出力のハッシュは `manifest.json`。
