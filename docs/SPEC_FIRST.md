# 仕様先行開発（共通ハーネス）
上流: https://github.com/koda24-cell/kotama-no-bouken/tree/8386d0f8de5e88de550c35c455783ea2c94634e0/tools/spec-harness
新規重要案件は spec/<task> ブランチで tools/spec-harness/spec.template.json を docs/specs/<task>/spec.json にコピー。要求・判断根拠・対象外・変更範囲・リスク・復旧・合格条件・テスト参照を記録し、仕様ファイルのみを初回コミット。その後制作・実装。既存案件は既存仕様を参照し、新規重要案件を既存扱いにしない。
イラスト: キャラクター設定、絵柄、保持対象、参照原本SHA、許可済みモデル、プロンプト、ネガティブプロンプト、構図、候補数、品質基準を記録。既存の JOB_TEMPLATE.md の制作YAMLを実行用として再利用し、重複する内容は参照で結ぶ。job-validate、allowlist、ClamAV、予算、安全、ユーザー承認を維持する。制作指示push前に仕様を保存。developmentから作成した新規spec/ブランチの初回制作では、手動・push共通のstudio-runがDocker取得前に仕様先行・差分範囲・対象job YAMLの変更・固定SHA・実ファイル一致を検査する。実制作とCIの隔離Git試験は同じ production_preflight.py を実行する。旧ブランチ・再開ジョブは従来どおり。main/旧ブランチへは未展開。実生成の検証とは区別する。
python -B tools/spec-harness/harness.py validate --spec docs/specs/<task>/spec.json
python -B tools/spec-harness/harness.py scope --strict --spec docs/specs/<task>/spec.json --base <base-sha>
python -B -m unittest discover -s tools/spec-harness -v
CIで仕様先行・差分範囲と単体テスト、実SHA/runの証拠を記録。既存ブランチはLEGACY。専門QAと人間承認は別。上流runner/hookは今回移植対象外。追加課金禁止、既存制作ジョブ変更なし。
developmentはmainの既存SHAから新設。既存のmain上の稼働ワークフロー、制作結果、未統合PRは変更しない。
