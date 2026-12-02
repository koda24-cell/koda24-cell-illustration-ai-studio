# Illustration AI Studio — 共同制作入口

GPT・Claude・Codex共通。無料CPUの汎用制作環境。最新main・対象PR・既存runを確認し、作品別正式素材とは分離する。

## 0. 最重要ルール（違反は即停止）
1. **モデル・データは許可リストのものだけ**使う。対象: Checkpoint / LoRA / LyCORIS / VAE / Embedding / ControlNet /
   IP-Adapter（＋画像エンコーダ）/ アップスケーラ / 評価モデル / Diffusers 構成ファイル / 参考・学習・評価用画像。
   - `allowlist/models.yaml`・`allowlist/images.yaml` に**ユーザーが明示指定したもの**だけを登録する（`added_by_user_instruction` に指示の出典を書く）。
   - 自動収集・人気ランキングや AI 判断による追加・自動更新・自動置換は**禁止**。バージョン（version_id）と SHA256 で固定する。
   - 必須依存（構成ファイル、IP-Adapter の画像エンコーダ等）が足りなくても**勝手に追加しない**。`DEPENDENCY_MISSING` として報告する。
   - 許可済みモデルの中から用途に合うものを選ぶこと、生成設定・パラメータの調整は許可されている。
2. **追加課金ゼロ**。従量課金 API（OpenAI 等）・有料/GPU ランナー・有料ストレージは使わない。`runs-on` は `ubuntu-latest` 等の標準ランナーのみ（`python -m studio budget-lint` が CI で検査）。無料枠を超えそうなら `budget-check` が停止させる。
3. **外部ファイルは取得直後に ClamAV 検査**（定義更新失敗・未導入は `BLOCKED_UNSCANNED` で停止）。圧縮ファイルは展開前の構造検査＋展開後の再スキャン。safetensors 優先、pickle 形式は既定で拒否。不明な外部コードは実行しない。
4. **認証情報を公開しない**。トークンは GitHub Secrets（`CIVITAI_API_TOKEN`, `HF_TOKEN`, `STUDIO_INPUT_KEY`）のみ。ログ・コミット・サイトに出さない。
5. **既存データを破壊・削除しない**。`studio-runs` ブランチは追記のみ（force push 禁止）。過去の生成結果は消さない。
6. **完成素材の無断正式採用は禁止**。自動評価は制作途中の改善用。採否は `approvals/approvals.yaml` にユーザーが記入する（AI は「承認」と書かない）。
7. 非公開の参考画像・個人データを公開サイトや公開リポジトリに平文で置かない（`public_ok: false` は `encrypted_path`）。

## 0.1 複数枚制作の必須並列起動（2026-11-29 ユーザー指示）
- 独立したイラスト候補は1枚につき1ジョブ YAML に分け、同じ push でキュー登録し、matrix で並列起動する。5枚なら5ジョブ。依存関係のある修正工程のみ同じジョブ内で順次実行する。
- 無料標準ランナーと費用ガードを維持し、利用可能な同時実行枠の範囲で起動する。枠不足による待機、実行ID未確認、重複実行の可能性は明示する。起動前に既存ランを確認し、不要な重複生成を避ける。
- 各候補に一意の job_id と保存先を付け、個別の生成失敗は他候補を停止させない。

## 作業別の参照
| 目的 | 資料 |
|---|---|
| 制作・並列・再開・保存 | [制作ガイド](docs/agent-guides/production.md)、[機能カタログ](docs/FEATURE_CATALOG.md) の該当機能 |
| モデル・画像の登録 | [登録手順](docs/MODEL_REGISTRATION.md)、allowlist |
| PhotoCraft・VectorCraft | [ArtCraft](docs/ARTCRAFT.md)、jobs/artcraft/ |
| エラー・検証 | [障害対応](docs/ERROR_RUNBOOK.md)、[実証記録](docs/VERIFICATION.md) の該当箇所 |
| コタマへの反映 | [統合手順](docs/KOTAMA_INTEGRATION.md) |

## 3. 報告ルール
- 「実装済み（コードあり）」「実動作確認済み（Actions/テストのログあり）」「未検証」を必ず区別する。ログ・run ID が無いものを確認済みと言わない。
- CPU で実用性が低い機能は、完成扱いせず所要時間と制約を記録する。
- 失敗・未取得・評価不能は隠さず記録する。

## 4. ブランチ・PR
- 機能追加・設定変更は機能ブランチ → PR → CI 合格後にマージ。`main` への直接 push はしない。
- `studio-runs` は Actions が制作結果を追記するデータ専用ブランチ（コードを置かない）。
- 必要な機能が一通り揃ったら区切る。過剰な制限や細かすぎる機能を際限なく追加しない。

新規機能は既存カタログを確認し、該当する手順・実証結果だけ取得する。過去の全ログを毎回読まない。旧全文は[固定原本](docs/AGENTS_HISTORY_20261202.md)。
