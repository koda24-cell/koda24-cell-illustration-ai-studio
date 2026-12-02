# Work自動起動・インペリアル実画像参照生成 G — 2026-12-02

ユーザー指示: 現在コタマのインペリアルに割り当てられている絵を、手動添付なしでGitHubからWorkへ取り込み、GPT標準画像生成の実参照に使用できるか単発実証する。画像1枚だけ。新規有料API、通常のSDジョブ、Blender、外部モデル導入は不要。

## 固定入力（ユーザー明示指定）
- repository: koda24-cell/kotama-no-bouken
- source commit: ffe8b950197f81c478b9d2faeb7a582f5d936e7c
- actual PNG: assets/characters/イラスト131.2.png
- expected Git blob SHA-1: cc1e9166e59bdcc21df64e1958ddf6784a2a9379
- expected bytes: 1303007
- display WebP: assets/characters/イラスト131.2.webp (blob 632b45b8e9cbfbb722d9610b1c0eea6f1f4ce512)
- assignment: data/jobs.js line 62, id imperial. Use the PNG, not a thumbnail or written description.
- Source URL: https://github.com/koda24-cell/kotama-no-bouken/blob/ffe8b950197f81c478b9d2faeb7a582f5d936e7c/assets/characters/%E3%82%A4%E3%83%A9%E3%82%B9%E3%83%88131.2.png

## Steps and evidence
1. Verify exact pull_request.opened event and this PR title; do not re-run an already attempted G. Check current game development, complete AGENTS.md and mandatory linked 3D handoff/asset policy/shared tooling docs; illustration studio AGENTS, FEATURE_CATALOG and VERIFICATION. Existing F/E tests remain independent. This test uses only the user-specified fixed image and native Work image generation, not the studio model pipeline. Follow all allowlist and source-rights requirements; stop if scope/permissions are incompatible.
2. Obtain real bytes via an authorized GitHub connection or official GitHub download. No auth bypass, no screenshot substitutes, no manual user download or upload. Check byte count, Git blob hash (SHA1 of git blob header + bytes), SHA256, ClamAV with current definitions, PNG signature, Pillow decode/verify/load, dimensions and mode. Fail closed if required validation is unavailable. Record actual results.
3. View decoded source visually in Work; describe a few concrete visible attributes of face, hair, armor, weapon, palette, silhouette and pose. Mark visual review separately from binary retrieval. Do not infer appearance from filename or descriptions.
4. If native Work image generation supports passing the actual decoded source as a reference image, provide that actual image directly. Confirm reference attachment/input using the available native tool evidence. Merely opening the image, providing a path, or describing it in text does not prove reference binding. If the execution environment has no native image-generation or reference-input capability, report BLOCKED_NO_NATIVE_REFERENCE_INPUT without generating a substitute. Do not use paid APIs, private endpoints, or another backend.
5. Generate exactly one new dynamic battle pose, preserving the original character's identity, facial features, hair, costume, armor, weapon design, proportions, linework, rendering, shading, and palette. Preserve the original drawing style; no redesign, no other references. Prefer plain background and full character visibility if feasible. Do not impose composition over identity; this is a proof of the reference pipeline rather than an adopted game asset.
6. Obtain actual output PNG, validate decoding/dimensions/format, ClamAV and SHA256, inspect original/output side by side. Record retained and changed features and any defects. A generated image alone does not prove actual reference binding. Mark result NOT_APPROVED. No fake results, no follow-up generation automatically.

## Direct private saving
- Before generation confirm permitted direct binary write capability and private destination. Use koda24-cell/2d-animation-studio (private, existing 2D production workspace) solely as an isolated battle-pose candidate experiment; read applicable current AGENTS and docs/WORKFLOW.md, docs/TOOLS.md, docs/HANDOFF.md (if main lacks these, inspect feature/animation-toolkit-phase1). Create isolated branch experiment/work-imperial-reference-g-20261202 from applicable source branch. No animation workflow or gameplay edits.
- Create only new files under experiments/work-imperial-reference-g-20261202/: generated.png, manifest.json, comparison.png if available, plus handoff.md; record source URL and verified hashes rather than duplicating original unnecessarily. Do not overwrite or merge anything. If unavailable, report blocker and preserve original/any actual output in private Work storage if available. No public derived images, no public progress site upload before user approval.
- Manifest must distinguish event_received, source_bytes_verified, source_visually_reviewed, actual_native_reference_bound, image_generated, output_visually_reviewed, private_git_saved. Each state true/false/unknown with evidence/reason, source fixed commit, source/output SHA256, byte counts, resolution, scan results, tool capabilities observed, generated pose prompt, output commit SHA and URL (in final report if self-referential).
- Report actual run evidence and private Git links to the user; no merge, no original overwrite, no official game asset change. Stop after this single experiment; do not keep Actions runners waiting for Work.
