# 騎士 長文プロンプト5候補

ChatGPTで生成した白銀・金・紺の騎士画像の目視記述から作成。元画像バイナリは投入せずtxt2imgのみ。厳密な同一キャラ・絵柄の再現保証なし。長文実装ブランチから独立。既存許可済みObsessionモデルとCPU標準ランナー、費用ガード維持。5独立ジョブ同一push、各1枚。未承認、正式ゲーム反映なし。各CLIP上限300内容トークン、超過時エラー。実測ETAはdenoiseのみ。

## 共通プロンプト

masterpiece, best quality, refined anime JRPG character concept art, solo adult male knight, handsome youthful face, sharp sapphire blue eyes, tousled layered pale blond hair with swept feathered locks, composed noble expression, tall athletic proportions, elegant polished white silver plate armor, fine restrained gold trim, sculpted overlapping breastplate, small blue gemstone in winged gold chest crest, high navy collar, asymmetrical layered pauldrons, engraved star and laurel emblem, articulated silver gauntlets, dark leather waist belts with gold buckles, layered hip armor, silver greaves and armored boots, long ivory tabard with gold heraldic embroidery, flowing white cape with deep navy lining and gold borders, braided gold shoulder cords, tasteful tassels, one long straight silver greatsword, wing shaped gilded crossguard, central faceted blue sapphire, navy wrapped grip, clean delicate linework, precise metal reflections, soft cel shading, controlled highlights, harmonious ivory gold navy palette, clear silhouette, full body head to toe, plain off-white background, subtle ground shadow, no scenery

## ネガティブ

nsfw, nudity, low quality, bad anatomy, bad hands, extra fingers, watermark, text, blurry, duplicate limbs, distorted fingers, distorted face, inconsistent eyes, broken perspective, floating objects, excessive saturation, harsh contrast, banding, jpeg artifacts, noisy lines, malformed clothing, disjointed accessories, crowded composition, overly sharp highlights, wrong shadows, distorted feet, deformed joints, repetitive patterns, cropped head, cropped feet, extra sword, bent blade, black armor, oversized gems, chibi, photorealistic, 3d render

## 差分

- standing / 正面立ち絵: front three quarter view, feet planted apart, both hands resting on the pommel of the sword standing vertically in front, blade tip on ground, face fully visible, quiet confident stance
- guard / 戦闘構え: dynamic three quarter view, staggered feet, bent front knee, both hands gripping the sword diagonally across the body, blade clear of face, natural elbow angles, cape trailing behind
- shoulder / 肩に剣を担ぐ: relaxed three quarter side view, one hand gripping sword hilt near shoulder, blade safely angled behind shoulder, free hand near waist, weight on rear leg, elegant contrapposto
- turn / 振り返り: three quarter rear view, head turning back toward viewer, face visible in profile, cape sweeping sideways showing navy lining, sword held low at side, natural torso twist
- heroic / 煽り構図: moderate low angle, heroic standing pose, one hand gripping lowered sword beside body, other hand relaxed near belt, shoulders squared, cape gently spreading, dignified commanding gaze, complete figure
