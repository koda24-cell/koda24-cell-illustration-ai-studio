# リーパー V5 ポーズ研究・5候補

ユーザーはV4より元絵を好む。従来のObsession設定・V3キャラ記述・ネガティブを維持し、構図だけを改善する比較。3枚txt2img、2枚は自作3D関節座標のOpenPoseを弱く（0.32）使用。IP-AdapterはV4の描画ノイズのため見送り。元の非公開参考画像は未取得・未入力。元絵の厳密な一致は保証しない。

POSEMANIACS公式公開カテゴリの存在・規約を確認。個別の3Dポーズ画像の閲覧/採取・ダウンロード・AI入力は行っていない。以下のリンクは人間が参照する候補カテゴリであり、個別ポーズの転写ではない。第12条の自動アクセス・ダウンロード・二次利用制限を尊重し、自作骨格と文章を使用。 https://www.posemaniacs.com/ja/terms-of-use

1. 斜め前の戦闘構え — https://www.posemaniacs.com/ja/poses/fighting
   waist up, three-quarter front view, shoulder line tilted, torso slightly twisted relative to pelvis, one hand gripping a long scythe diagonally across the lower foreground, relaxed other hand near waist, chin gently lowered, calm confident gaze, natural elbow flexion, delicate flowing hair
   通常生成、制御なし

2. 手を伸ばす詠唱 — https://www.posemaniacs.com/ja/poses/pointing
   waist up, slightly elevated camera, one arm gently reaching toward viewer with relaxed open hand, coherent foreshortening, opposite arm holding scythe near shoulder, natural wrist and finger articulation, asymmetrical shoulders, soft mysterious smile, very subtle violet glow
   独立自作骨格、OpenPose 0.32

3. 肩越しの振り返り — https://www.posemaniacs.com/ja/poses/twisting-neck
   waist up, graceful three-quarter side-rear pose, turning head back over shoulder toward viewer, shoulders and pelvis facing different directions, natural neck twist, scythe carried diagonally behind shoulder, face visible and beautifully lit, hair following turn in soft curved strands
   通常生成、制御なし

4. 大鎌が映える煽り — https://www.posemaniacs.com/ja/poses/raising-arm
   waist up, moderate low angle three-quarter view, one elbow lifted outward, scythe held above and to the side, blade arcing across open negative space rather than hiding face, slight forward torso lean, believable grip, elegant confident gaze, sleeves and veil flowing naturally
   独立自作骨格、OpenPose 0.32

5. 静かな正面とひねり — https://www.posemaniacs.com/ja/poses/twisting-body
   waist up, near-frontal portrait, subtle contrapposto, ribcage slightly turned relative to hips, one shoulder gently lowered, natural soft S curve through torso, relaxed fingers near waist, one ornate scythe held diagonally behind body, quietly commanding expression, elegant restrained silhouette, delicate detailing
   通常生成、制御なし

各1枚独立ジョブ、標準CPU、832×1216、24step、CFG4.5。無料枠ガードと保存フロー維持。完成候補は未承認。追加修正は実画像評価後に判断。
