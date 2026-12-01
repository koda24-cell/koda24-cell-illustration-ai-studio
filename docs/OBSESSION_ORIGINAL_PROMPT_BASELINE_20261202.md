# Obsession original prompt baseline (2026-12-02)

Status: user-requested baseline restored for V8 trial; visual match not verified; not a global runtime override. Original positive texts recovered from user messages (Kaf 2026-11-26 15:40 UTC; Hina 2026-11-27 15:49 UTC). Preserve exact spelling and escaped parentheses below. Character-specific tags are not fixed style tags. No reference image was retrieved or supplied. Original negative is preserved verbatim, plus `nsfw` for nonsexual production. Artist names are prompt tags supplied by the user, not a claim of authorship.

## Kaf original
```text
very awa, 1girl, kaf \(kamitsubaki studio\), pink theme, sushispin, aspara, reoen, kamo kamen, dutch angle, from above, dappled sunlight, against railing, black jacket, black socks, blazer, blue skirt, cherry blossoms, closed mouth, falling petals, medium hair, multicolored eyes, outdoors, petals, pink hair, plaid skirt, pleated skirt, school uniform, looking afar, twin braids, wind, solo, virtual youtuber, yellow pupils, half-closed eyes, street, refraction, perspective, white theme, cinematic, bloom, isshiki \(ffmania7\), depth of field, masterpiece, best quality, good quality, newest
```

## Hina original
```text
very awa, 1girl, hina \(blue archive\), lack, kitada mo, quasarcake, rei \(sanbonzakura\), timbougami, hood \(james x\), modare, dutch angle, blurry foreground, black horns, black skirt, black thighhighs, demon horns, on couch, elbow rest, elbow on knee, outstretched arm, holding own arm, sittnig, leaning back, demon wings, half-closed eyes, knees up, halo, long hair, looking at viewer, low wings, purple eyes, purple wings, sleeveless shirt, solo, white hair, white shirt, feet out of frame, depth of field, backlighting, white theme, book stack, paper, blurry foreground, blurry background, masterpiece, best quality, good quality, newest
```

## Original negative
```text
worst quality, bad quality, low quality, old, oldest, jpeg artifacts, watermark, unfinished
```

## Reusable baseline
- Quality: very awa, masterpiece, best quality, good quality, newest
- Kaf style tags: sushispin, aspara, reoen, kamo kamen, isshiki \(ffmania7\)
- Hina style tags: lack, kitada mo, quasarcake, rei \(sanbonzakura\), timbougami, hood \(james x\), modare
- Ordinary visual vocabulary: dutch angle, depth of field, white theme, half-closed eyes; Kaf: dappled sunlight, wind, refraction, perspective, cinematic, bloom; Hina: blurry foreground, blurry background, backlighting. Select relevant tags for each composition. Do not force conflicting camera/eye directions.
- Character, outfit and pose remain separate. Keep original quality tags early to protect first-window conditioning. Negative: original plus nsfw; no extra exposure/style restrictions. No ControlNet or IP-Adapter. Keep successful V7 832x1216, Euler, CFG4.5, FP32, 24 steps, same model hash and long-prompt implementation; no new dependency. Three unique jobs, same push. Previous V7 seeds reused for approximate pose comparisons, not a controlled single-variable ablation. User review required before formal adoption. Base is documented for reuse; no global override or main merge.

## V8 jobs
- `reaper-v8-01-hina-low-20261202`: リーパーV8 ヒナ系・強い煽り
- `reaper-v8-02-kaf-overhead-20261202`: リーパーV8 花譜系・強い俯瞰
- `reaper-v8-03-blend-oblique-20261202`: リーパーV8 花譜・ヒナ融合・斜め鎌構え
