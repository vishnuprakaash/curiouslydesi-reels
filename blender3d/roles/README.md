# Role costume kit (test, not in the daily pipeline)

Goal (Vishnu, Dec 31): characters should look like who they are (king, British king, farmer, doctor, engineer, even animals), not generic modern humans.

## What this is
`costumes.py` dresses one free rigged base character per role, using procedural pieces (turban, crown, wig, robe, sash, sceptre...) parented to bones, and repaints the base's colour swatches (skin, hair, tunic, boots). `roles.py` has the helpers, `clip.py` renders a role with a KayKit animation, `stage.py` is scene setup. A new role is about 30 lines.

Base: KayKit Adventurers, CC0, 76 animations (idle, walk, sit, interact, cheer, cast...), glTF with one shared rig.
`git clone https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0 /tmp/kaykit`, then
`KAYKIT=/tmp/kaykit OUT=/tmp/o python clip.py mughal Interact 0 35` (bpy 5.x, ~10 s/frame at 540x960, 10 samples, 2 threads).

Test clip: `roles-test.mp4` (Mughal emperor, British king), sent to Telegram only.

## Licences (checked Dec 31 2026)
| Source | Licence | Commercial | Notes |
|---|---|---|---|
| KayKit Adventurers/Skeletons (GitHub) | CC0 (LICENSE.txt in repo) | yes, no credit needed | used here |
| Quaternius Universal Base Characters, Modular Character Outfits Fantasy, Ultimate Animated Animals (site says CC0) | CC0 | yes | realistic proportions + 12 outfits; hosted on itch.io / Google Drive, not reachable from this sandbox |
| Quaternius Characters Fantasy Races | "QAL" (not CC0) | read terms first | skip until read |
| Kenney characters | CC0 | yes | kenney.nl blocked here |
| Mixamo | Adobe terms: free incl. commercial use inside a project, no redistribution of raw assets | yes, with Adobe login | needs manual download on Vishnu's PC, no CI fetch |
| MakeHuman / MPFB2 outputs and system assets | CC0 outputs | yes | realistic humans, heavier setup |
| Sketchfab / Poly Pizza | mixed CC0 / CC-BY | CC-BY needs credit | check each model |
| Public-domain paintings (Mughal miniatures, Victorian portraits) | PD if artist died 100+ years ago | yes | 2D cut-outs, photos only from runners (Commons blocked in sandbox) |

## Options
1. Procedural costume kit on KayKit (built, this folder). Pros: free, CC0, deterministic, animations ready, roles look right in 1 glance, cheap CPU. Cons: chibi game style, rigid skirts/capes (no cloth), each role needs hand-built props.
2. Quaternius Universal Base Characters + Outfits (CC0). Pros: realistic proportions, real clothes and hair. Cons: itch.io download needs host approval, outfits are fantasy-leaning, still needs kitbashed period pieces; animations need retargeting (Universal Animation Library).
3. Mixamo characters/animations. Pros: many rigs and motions. Cons: Adobe login, no CI automation, look is generic.
4. 2D cut-outs from public-domain art with parallax. Pros: authentic period look, near-zero render cost (fits the archival prototype). Cons: stylistic mismatch with 3D scenes, only for historical roles.
5. AI image-to-video. Cons: GPU needed, not free on runners.

## Pick
Option 1 as the daily-capable core (add roles as small functions: farmer, doctor, engineer, soldier, scientist, plus Quaternius animals), option 4 for real historical portraits, option 2 later if Vishnu wants realistic proportions.

## Update Dec 31: flat 2D characters (Vishnu's preference)
Vishnu: keep our existing backgrounds; place only the characters small on them, and prefer 2D animation-style over lego-like 3D. `flat2d/role2d.py` draws storybook cut-out characters with Pillow (no assets, no licence issue, CPU, ~0.1 s/frame): mughal, british_king, farmer, doctor, each with walk cycle, blink and prop. `flat2d/comp.py` overlays them with soft shadows on a real reel video (test: vox-kolkata-wetlands map). A new role is one dict. Placement must stay out of the gate's text zones (captions 1180-1450 px in 1080x1920), which the test did not enforce yet.
