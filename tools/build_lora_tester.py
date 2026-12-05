"""Lestat LoRA Tester (Krea 2). Run: python build_lora_tester.py ../workflows/lestat_lora_tester.json

Same prompt, same seed, 12 slots. Each slot adds one LoRA (or one strength of the same LoRA)
on top of the base model, so the only difference between the 12 images is the LoRA.
"""
import sys
from wf import Workflow, HERO, OUT, check

PATH = sys.argv[1]
w = Workflow("lora-tester", "1.0.0")
node, link = w.node, w.link
SLOTS = 12

DEFAULT_PROMPT = (
    "ohwx woman, close-up portrait of a fictional 24 year old woman looking straight into the camera with a soft, "
    "confident half-smile. Natural window light from the left, a clear catchlight in both eyes, real skin with visible "
    "pores, a small mole on her cheek. Plain warm beige wall behind her. Candid phone photo, eye level."
)

w.title("LESTAT  ·  LoRA Tester", width=1300)

# 1. Models (base for every slot)
unet = node("UNETLoader", (20, 50), ["krea2_raw_bf16.safetensors", "default"], "Krea 2 Raw", size=(320, 100), outputs=[("MODEL", "MODEL")])
clip = node("CLIPLoader", (20, 190), ["qwen3vl_4b_bf16.safetensors", "krea2", "default"], "Text encoder (Qwen3-VL 4B)", size=(320, 130),
            outputs=[("CLIP", "CLIP")])
vae = node("VAELoader", (20, 360), ["qwen_image_vae.safetensors"], "VAE", size=(320, 70), outputs=[("VAE", "VAE")])
base = node("Power Lora Loader (rgthree)", (370, 50),
            [{}, {"type": "PowerLoraLoaderHeaderWidget"},
             {"on": True, "lora": "(Krea 2) 8-Step Turbo Distill Rank 256 V2026.1.safetensors", "strength": 0.8, "strengthTwo": None},
             {"on": True, "lora": "RealisticSnapshotKrea2V2.safetensors", "strength": 0.6, "strengthTwo": None},
             {}, ""],
            "Base LoRAs (same for all slots)", size=(330, 180), inputs=[("model", "MODEL"), ("clip", "CLIP")],
            outputs=[("MODEL", "MODEL"), ("CLIP", "CLIP")], props={"Show Strengths": "Single Strength"})
shift = node("ModelSamplingAuraFlow", (370, 260), [6], "Realism shift (6)", size=(330, 70), inputs=[("model", "MODEL")], outputs=[("MODEL", "MODEL")])
link(unet, 0, base, "model"); link(clip, 0, base, "clip"); link(base, 0, shift, "model")

# 2. Control panel
prompt = node("PrimitiveStringMultiline", (760, 50), [DEFAULT_PROMPT], "✍ Test prompt (include your trigger word)", size=(460, 260),
              outputs=[("STRING", "STRING")], color=HERO)
enc = node("CLIPTextEncode", (760, 340), [""], "Encode prompt", size=(300, 90), inputs=[("clip", "CLIP"), ("text", "STRING", "w")],
           outputs=[("CONDITIONING", "CONDITIONING")])
link(base, 1, enc, "clip"); link(prompt, 0, enc, "text")
neg = node("ConditioningZeroOut", (760, 460), None, "No negative (cfg 1)", size=(300, 50), inputs=[("conditioning", "CONDITIONING")],
           outputs=[("CONDITIONING", "CONDITIONING")])
link(enc, 0, neg, "conditioning")
res = node("EmptySD3LatentImage", (1250, 50), [1024, 1360, 1], "Size (1024x1360 = 3:4)", size=(300, 130), outputs=[("LATENT", "LATENT")], color=HERO)
seed = node("PrimitiveInt", (1250, 210), [424242, "fixed"], "Seed (same for all slots)", size=(300, 90), outputs=[("INT", "INT")], color=HERO)
steps = node("PrimitiveInt", (1250, 330), [8, "fixed"], "Steps (8 with turbo)", size=(300, 90), outputs=[("INT", "INT")], color=HERO)

# 3. Slots
XS, YS, DX, DY = 1650, 50, 340, 560
labelled = []
for i in range(SLOTS):
    col, row = i % 4, i // 4
    x, y = XS + col * DX * 1, YS + row * DY
    n = i + 1
    lo = node("Power Lora Loader (rgthree)", (x, y), [{}, {"type": "PowerLoraLoaderHeaderWidget"}, {}, ""], f"Slot {n:02d} · LoRA",
              size=(320, 120), inputs=[("model", "MODEL", "o"), ("clip", "CLIP", "o")], outputs=[("MODEL", "MODEL"), ("CLIP", "CLIP")],
              props={"Show Strengths": "Single Strength"}, color=HERO)
    link(shift, 0, lo, "model")
    ks = node("KSampler", (x, y + 140), [424242, "fixed", 8, 1, "euler", "simple", 1], f"Slot {n:02d} · Sample", size=(320, 270),
              inputs=[("model", "MODEL"), ("positive", "CONDITIONING"), ("negative", "CONDITIONING"), ("latent_image", "LATENT"),
                      ("seed", "INT", "w"), ("steps", "INT", "w")], outputs=[("LATENT", "LATENT")])
    link(lo, 0, ks, "model"); link(enc, 0, ks, "positive"); link(neg, 0, ks, "negative"); link(res, 0, ks, "latent_image")
    link(seed, 0, ks, "seed"); link(steps, 0, ks, "steps")
    dec = node("VAEDecode", (x, y + 430), None, f"Slot {n:02d} · Decode", size=(320, 50), inputs=[("samples", "LATENT"), ("vae", "VAE")],
               outputs=[("IMAGE", "IMAGE")])
    link(ks, 0, dec, "samples"); link(vae, 0, dec, "vae")
    lab = node("AddLabel", (x, y + 500), [24, 10, 72, 48, "white", "black", "TTNorms-Black.otf", f"SLOT {n:02d}", "up"],
               f"Slot {n:02d} · Label", size=(320, 60), inputs=[("image", "IMAGE"), ("caption", "STRING", "o")], outputs=[("IMAGE", "IMAGE")],
               props={}, color=None, mode=0)
    lab["flags"] = {"collapsed": True}
    link(dec, 0, lab, "image")
    labelled.append(lab)

# 4. Grid: 3 rows of 4
GX = XS + 4 * DX + 60
rows = []
for r in range(3):
    prev = labelled[r * 4]
    for c in range(1, 4):
        st = node("ImageStitch", (GX, 50 + r * 330 + (c - 1) * 100), ["right", True, 12, "black"], f"Row {r + 1} · join {c}", size=(280, 80),
                  inputs=[("image1", "IMAGE"), ("image2", "IMAGE", "o")], outputs=[("IMAGE", "IMAGE")])
        st["flags"] = {"collapsed": True}
        link(prev, 0, st, "image1"); link(labelled[r * 4 + c], 0, st, "image2")
        prev = st
    rows.append(prev)
v1 = node("ImageStitch", (GX, 1050), ["down", True, 12, "black"], "Rows 1+2", size=(280, 80), inputs=[("image1", "IMAGE"), ("image2", "IMAGE", "o")],
          outputs=[("IMAGE", "IMAGE")])
link(rows[0], 0, v1, "image1"); link(rows[1], 0, v1, "image2")
v2 = node("ImageStitch", (GX, 1150), ["down", True, 12, "black"], "Rows 1-3", size=(280, 80), inputs=[("image1", "IMAGE"), ("image2", "IMAGE", "o")],
          outputs=[("IMAGE", "IMAGE")])
link(v1, 0, v2, "image1"); link(rows[2], 0, v2, "image2")
save = node("SaveImage", (GX + 320, 50), ["Lestat/LoRA_Test/grid"], "★ Comparison grid", size=(900, 1180), inputs=[("images", "IMAGE")], color=OUT)
link(v2, 0, save, "images")

w.note((20, 480), """
## What it does
Same prompt, same seed, 12 slots. Each slot adds **one** LoRA on top of the base model, so the only difference between the images is that LoRA. Use it to pick the best epoch of a character LoRA, or the best strength.

## How to use
1. Put your LoRA files in `models/loras` (Installer → Custom models).
2. In each **Slot NN · LoRA** press *Add Lora* and pick a file. Two ways to test:
   - **Epochs:** a different epoch in each slot, all at strength 1.0.
   - **Strength:** the same LoRA in every slot at 0.4, 0.5, ... 1.5.
3. Write your **trigger word** in the prompt (the default uses `ohwx woman`).
4. Press **Run**. The grid is saved to `Lestat/LoRA_Test`.

An empty slot renders the base model with no LoRA - a useful "control" image.

## What to look for
- **Likeness:** same face in every slot that should look like her.
- **Overcooked:** waxy skin, burnt colours, the same expression every time = too strong or too many steps.
- **Undercooked:** the face drifts to a generic woman = too weak or too early.
""", """
## מה זה עושה
‏אותו פרומפט ואותו Seed, ב-12 משבצות. ‏כל משבצת מוסיפה LoRA **אחד** מעל המודל הבסיסי. ‏לכן ההבדל היחיד בין התמונות הוא ה-LoRA. ‏בוחרים כך את ה-Epoch הכי טוב של LoRA לדמות, או את העוצמה הכי טובה.

## איך משתמשים
1. שמים את קובצי ה-LoRA בתיקייה models/loras, דרך ה-Installer במסך Custom models.
2. בכל צומת **Slot NN · LoRA** לוחצים Add Lora ובוחרים קובץ. ‏יש שתי דרכים לבדוק:
   - **Epochs:** ‏Epoch אחר בכל משבצת, כולם בעוצמה 1.0.
   - **עוצמה:** אותו LoRA בכל המשבצות, בעוצמות 0.4, ‏0.5 וכן הלאה, עד 1.5.
3. כותבים בפרומפט את **מילת ההפעלה** של ה-LoRA. ‏בברירת המחדל היא ohwx woman.
4. לוחצים **Run**. ‏הרשת נשמרת בתיקייה Lestat/LoRA_Test.

‏משבצת ריקה מייצרת את המודל הבסיסי בלי LoRA. ‏זו תמונת ביקורת שימושית.

## על מה מסתכלים
- **דמיון:** אותן פנים בכל משבצת שאמורה להיראות כמוה.
- **"שרוף":** עור שעווה, צבעים שרופים, אותה הבעה כל פעם. ‏זה אומר עוצמה חזקה מדי, או Epoch מאוחר מדי.
- **"חסר":** הפנים נסחפות לאישה כללית. ‏זה אומר עוצמה חלשה מדי, או Epoch מוקדם מדי.
""", "Start here · התחל כאן", size=(700, 1000))

w.group("1 · Models", (0, 0, 720, 1500), "models")
w.group("2 · Control Panel", (740, 0, 830, 560), "control")
w.group("3 · Test Slots", (XS - 20, 0, 4 * DX + 20, 3 * DY + 40), "generate")
w.group("4 · Comparison Grid", (GX - 20, 0, 1260, 1260), "output")
w.save(PATH, scale=0.28)
check(PATH)
