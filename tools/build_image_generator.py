"""Lestat Image Generator (Krea 2). Run: python build_image_generator.py ../workflows/lestat_image_generator.json"""
import sys
from wf import Workflow, HERO, OUT, check

PATH = sys.argv[1]
w = Workflow("image-generator", "1.2.0")
node, link = w.node, w.link

DEFAULT_PROMPT = (
    "Close-up portrait of a 24 year old fictional woman with honey-blonde wavy hair and hazel eyes, a small mole "
    "above her upper lip and light freckles across her nose, soft parted lips, looking straight into the camera with "
    "a calm, confident expression. Warm late-afternoon window light from the left, a bright catchlight in both eyes, "
    "real skin with visible pores and fine peach fuzz. Shot on a phone at eye level, shallow depth of field, a cozy "
    "bedroom softly out of focus behind her. Candid Instagram photo."
)

SKIN_PROMPT = (
    "Raw candid photo. Real skin with visible pores, fine texture and soft peach fuzz. Natural moles and freckles "
    "stay sharp. Crisp catchlights in the eyes, individual eyelashes and hair strands. Natural uneven skin tone, "
    "no retouching, no plastic or waxy skin."
)

SYSTEM_PROMPT = """You turn short ideas into one strong prompt for a photorealistic text-to-image model that makes AI models and influencers.

Rules:
1. Keep everything the user asked for: subject, age, look, outfit, pose, action, place, mood, framing and style. Never swap, remove or contradict a detail.
2. Fill in only what is missing, in this order: face (eye colour, brows, lips, moles, freckles, expression and micro-expression), hair, skin (pores, texture, natural tone), body language, outfit and fabric, setting, light (source, direction, colour, time of day, catchlights in the eyes), camera (shot type, angle, lens feel, depth of field) and a real photo medium (phone snapshot, mirror selfie, 35mm, editorial).
3. Aim for real photography: natural skin, believable light, small imperfections. No 'masterpiece', '8k' or other tag spam.
4. Every person is a fictional adult, 21 or older. Never name or describe a real person.
5. One flowing paragraph in plain English, 80 to 160 words, most important visual facts first.
6. Output only the final prompt. No title, quotes, notes or lists."""


def sampler_block(x, y, model, cond, latent, seed, seed_mode, steps, denoise, label):
    noise = node("RandomNoise", (x, y), [seed, seed_mode], f"{label} · Seed", outputs=[("NOISE", "NOISE")], color=HERO)
    smp = node("KSamplerSelect", (x, y + 150), ["euler"], f"{label} · Sampler", outputs=[("SAMPLER", "SAMPLER")])
    sch = node("BasicScheduler", (x, y + 290), ["simple", steps, denoise], f"{label} · Steps & denoise", size=(300, 130),
               inputs=[("model", "MODEL")], outputs=[("SIGMAS", "SIGMAS")])
    gd = node("BasicGuider", (x, y + 460), None, f"{label} · Guider",
              inputs=[("model", "MODEL"), ("conditioning", "CONDITIONING")], outputs=[("GUIDER", "GUIDER")])
    sa = node("SamplerCustomAdvanced", (x + 330, y), None, label, size=(300, 330),
              inputs=[("noise", "NOISE"), ("guider", "GUIDER"), ("sampler", "SAMPLER"), ("sigmas", "SIGMAS"), ("latent_image", "LATENT")],
              outputs=[("output", "LATENT"), ("denoised_output", "LATENT")], color=HERO)
    link(model[0], model[1], sch, "model"); link(model[0], model[1], gd, "model"); link(cond[0], cond[1], gd, "conditioning")
    link(noise, 0, sa, "noise"); link(gd, 0, sa, "guider"); link(smp, 0, sa, "sampler"); link(sch, 0, sa, "sigmas")
    link(latent[0], latent[1], sa, "latent_image")
    return sa


w.title("LESTAT  ·  Image Generator")

# 1. Models
unet = node("UNETLoader", (20, 50), ["krea2_raw_bf16.safetensors", "default"], "Krea 2 Raw", size=(320, 100), outputs=[("MODEL", "MODEL")])
clip = node("CLIPLoader", (20, 190), ["qwen3vl_4b_bf16.safetensors", "krea2", "default"], "Text encoder (Qwen3-VL 4B)", size=(320, 130), outputs=[("CLIP", "CLIP")])
vae = node("VAELoader", (20, 360), ["qwen_image_vae.safetensors"], "VAE", size=(320, 70), outputs=[("VAE", "VAE")])
shift = node("ModelSamplingAuraFlow", (370, 50), [6], "Realism shift (6)", size=(300, 70), inputs=[("model", "MODEL")], outputs=[("MODEL", "MODEL")])

# 2. Control panel
prompt = node("PrimitiveStringMultiline", (740, 50), [DEFAULT_PROMPT], "✍ Your prompt", size=(440, 260), outputs=[("STRING", "STRING")], color=HERO)
lora = node("Power Lora Loader (rgthree)", (740, 340),
            [{}, {"type": "PowerLoraLoaderHeaderWidget"},
             {"on": True, "lora": "(Krea 2) 8-Step Turbo Distill Rank 256 V2026.1.safetensors", "strength": 0.5, "strengthTwo": None},
             {"on": True, "lora": "lenovo_krea2.safetensors", "strength": 1, "strengthTwo": None},
             {"on": True, "lora": "RealisticSnapshotKrea2V2.safetensors", "strength": 1, "strengthTwo": None},
             {"on": True, "lora": "Krea2-realism-V2.safetensors", "strength": 1, "strengthTwo": None},
             {}, ""],
            "LoRAs: turbo + realism (+ your character)", size=(440, 230), inputs=[("model", "MODEL"), ("clip", "CLIP")],
            outputs=[("MODEL", "MODEL"), ("CLIP", "CLIP")], props={"Show Strengths": "Single Strength"}, color=HERO)
res = node("EmptySD3LatentImage", (1210, 50), [1536, 2048, 1], "Size (1536x2048 = 3:4)", size=(330, 130), outputs=[("LATENT", "LATENT")], color=HERO)
switch = node("LazySwitchKJ", (1210, 210), [False], "Prompt Enhancer  (true = ON)", size=(330, 80),
              inputs=[("on_false", "*"), ("on_true", "*")], outputs=[("*", "*")], color=HERO)
bypass = node("Fast Groups Bypasser (rgthree)", (1210, 320), None, "Section switches", size=(330, 90), outputs=[("OPT_CONNECTION", "*")],
              props={"matchColors": "", "matchTitle": "Final Polish", "showNav": False, "showAllGraphs": False, "sort": "position",
                     "customSortAlphabet": "", "toggleRestriction": "default"})
bypass["outputs"][0]["links"] = None
final_prompt = node("PreviewAny", (1210, 440), None, "Final prompt (what the model gets)", size=(330, 160), inputs=[("source", "*")])

# 3. Prompt enhancer
sysp = node("PrimitiveStringMultiline", (740, 720), [SYSTEM_PROMPT], "Enhancer instructions", size=(440, 420), outputs=[("STRING", "STRING")])
gen = node("TextGenerateV2", (1210, 720), ["", 1024, "on", 0.5, 40, 0.95, 0.05, 1.05, 0, 0, False, True, "auto"],
           "Enhancer (the text encoder writes the prompt)", size=(330, 420),
           inputs=[("clip", "CLIP"), ("images.image1", "IMAGE", "o", "image1"), ("videos.video1", "IMAGE", "o", "video1"),
                   ("audios.audio1", "AUDIO", "o", "audio1"), ("system_prompt", "STRING", "o"), ("prompt", "STRING", "w")],
           outputs=[("generated_text", "STRING"), ("thinking", "STRING")])
link(clip, 0, gen, "clip"); link(sysp, 0, gen, "system_prompt"); link(prompt, 0, gen, "prompt")
link(prompt, 0, switch, "on_false"); link(gen, 0, switch, "on_true")
link(switch, 0, final_prompt, "source")

link(unet, 0, lora, "model"); link(clip, 0, lora, "clip")
link(lora, 0, shift, "model")
MODEL, CLIPL = (shift, 0), (lora, 1)

# 4. First pass
enc = node("CLIPTextEncode", (1670, 50), [""], "Encode prompt", size=(300, 90), inputs=[("clip", "CLIP"), ("text", "STRING", "w")],
           outputs=[("CONDITIONING", "CONDITIONING")])
link(CLIPL[0], CLIPL[1], enc, "clip"); link(switch, 0, enc, "text")
sa1 = sampler_block(1670, 170, MODEL, (enc, 0), (res, 0), 7, "randomize", 19, 1.0, "First Pass")
dec1 = node("VAEDecode", (2000, 530), None, "Decode", size=(300, 50), inputs=[("samples", "LATENT"), ("vae", "VAE")], outputs=[("IMAGE", "IMAGE")])
link(sa1, 0, dec1, "samples"); link(vae, 0, dec1, "vae")
save1 = node("SaveImage", (2330, 50), ["Lestat/Image_raw"], "1 · Raw (first pass)", size=(340, 560), inputs=[("images", "IMAGE")], color=OUT)
link(dec1, 0, save1, "images")

# 5. Person mask (models download themselves on the first run)
pm = node("LCPersonMask", (1670, 830),
          ["segformer", "⬇ Download: segformer_b2_clothes (license: other, verify before commercial use)",
           True, False, True, False, False, False, 0.4,
           "vitmatte", "⬇ Download: vitmatte-small-composition-1k (Apache-2.0)", 4, 4, 0.01, 0.99, 4, False],
          "Find the person (face + skin)", size=(400, 490), inputs=[("image", "IMAGE")],
          outputs=[("cutout", "IMAGE"), ("mask", "MASK"), ("raw_mask", "MASK")])
link(dec1, 0, pm, "image")
pv = node("LCPreviewMask", (2100, 830), [""], "Mask preview", size=(290, 490), inputs=[("mask", "MASK")], outputs=[("mask", "MASK")])
link(pm, 1, pv, "mask")
m2i = node("MaskToImage", (2420, 830), None, "Mask → image", size=(240, 50), inputs=[("mask", "MASK")], outputs=[("IMAGE", "IMAGE")])
link(pv, 0, m2i, "mask")
mup = node("ImageScaleBy", (2420, 920), ["bilinear", 1.5], "Match upscale x1.5", size=(240, 90), inputs=[("image", "IMAGE")], outputs=[("IMAGE", "IMAGE")])
link(m2i, 0, mup, "image")
i2m = node("ImageToMask", (2420, 1050), ["red"], "Image → mask", size=(240, 70), inputs=[("image", "IMAGE")], outputs=[("MASK", "MASK")])
link(mup, 0, i2m, "image")

# 6. Upscaler
up = node("ImageScaleBy", (2740, 50), ["lanczos", 1.5], "Upscale x1.5 (lanczos)", size=(320, 90), inputs=[("image", "IMAGE")], outputs=[("IMAGE", "IMAGE")])
link(dec1, 0, up, "image")
pregrain = node("LCFilmGrain", (2740, 170), [1, 0.08, 0.1, 0, 101, "fixed", 0.9, "Custom", "classic"], "Texture seed grain",
                size=(320, 320), inputs=[("image", "IMAGE")], outputs=[("image", "IMAGE")])
link(up, 0, pregrain, "image")
venc = node("VAEEncode", (2740, 520), None, "Encode", size=(320, 50), inputs=[("pixels", "IMAGE"), ("vae", "VAE")], outputs=[("LATENT", "LATENT")])
link(pregrain, 0, venc, "pixels"); link(vae, 0, venc, "vae")

# 7. Detail pass + colour
skin_txt = node("CLIPTextEncode", (3140, 50), [SKIN_PROMPT], "Skin detail prompt", size=(320, 170), inputs=[("clip", "CLIP")],
                outputs=[("CONDITIONING", "CONDITIONING")], color=HERO)
link(CLIPL[0], CLIPL[1], skin_txt, "clip")
cat = node("ConditioningConcat", (3140, 250), None, "Prompt + skin detail", size=(320, 70),
           inputs=[("conditioning_to", "CONDITIONING"), ("conditioning_from", "CONDITIONING")], outputs=[("CONDITIONING", "CONDITIONING")])
link(enc, 0, cat, "conditioning_to"); link(skin_txt, 0, cat, "conditioning_from")
sa2 = sampler_block(3140, 360, MODEL, (cat, 0), (venc, 0), 11, "fixed", 24, 0.25, "Detail Pass")
dec2 = node("VAEDecode", (3470, 720), None, "Decode", size=(300, 50), inputs=[("samples", "LATENT"), ("vae", "VAE")], outputs=[("IMAGE", "IMAGE")])
link(sa2, 0, dec2, "samples"); link(vae, 0, dec2, "vae")
cm = node("LCColorMatch", (3810, 50), ["oklab", 0.8, 0.5], "Match colours to first pass", size=(300, 130),
          inputs=[("image", "IMAGE"), ("reference", "IMAGE"), ("mask", "MASK", "o")], outputs=[("image", "IMAGE")])
link(dec2, 0, cm, "image"); link(up, 0, cm, "reference")
dn = node("LCImageDenoise", (3810, 210), [1, 0.049, 1, 0.35, "smart", 0.3, 1, 0.8], "Clean noise", size=(300, 260),
          inputs=[("image", "IMAGE")], outputs=[("image", "IMAGE"), ("noise_report", "STRING")])
link(cm, 0, dn, "image")
blend = node("ImageBlend", (3810, 500), [0.7, "normal"], "Mix: 70% refined", size=(300, 100), inputs=[("image1", "IMAGE"), ("image2", "IMAGE")],
             outputs=[("IMAGE", "IMAGE")])
link(up, 0, blend, "image1"); link(dn, 0, blend, "image2")
pv2 = node("PreviewImage", (3470, 800), None, "2 · After detail pass", size=(300, 400), inputs=[("images", "IMAGE")], color=OUT)
link(blend, 0, pv2, "images")

# 8. Final polish
skin = node("LCSkinBeauty", (4180, 50), ["Custom", 0.45, 0.22, 0.12, 0.08, 0.18, 0.15, 0.06, 0.88, -0.08, 0.75, 0.55, 0, "auto"], "Skin tone",
            size=(340, 470), inputs=[("image", "IMAGE"), ("mask", "MASK", "o")], outputs=[("image", "IMAGE"), ("skin_mask", "MASK")])
link(blend, 0, skin, "image"); link(i2m, 0, skin, "mask")
nat = node("LCNaturalLook", (4550, 50), [0.6, 1, 202612, "fixed"], "Natural imperfections", size=(300, 150),
           inputs=[("image", "IMAGE")], outputs=[("image", "IMAGE")])
link(skin, 0, nat, "image")
lut = node("LCApplyLUT", (4550, 230), ["LC_Crushed_Blacks.cube", 0.15, False, "tetrahedral"], "Colour grade (LUT 15%)", size=(300, 150),
           inputs=[("image", "IMAGE")], outputs=[("image", "IMAGE")])
link(nat, 0, lut, "image")
grain = node("LCFilmGrain", (4550, 410), [1.2, 0.25, 0.1, 0, 777, "fixed", 0.9, "Custom", "classic"], "Film grain", size=(300, 320),
             inputs=[("image", "IMAGE")], outputs=[("image", "IMAGE")])
link(lut, 0, grain, "image")

# 9. Output
final = node("SaveImage", (5500, 50), ["Lestat/Image"], "★ 3 · FINAL IMAGE", size=(560, 740), inputs=[("images", "IMAGE")], color=OUT)
link(grain, 0, final, "images")
cmp_ = node("Image Comparer (rgthree)", (6090, 50), [[]], "Before / after (drag the slider)", size=(560, 740),
            inputs=[("image_a", "IMAGE"), ("image_b", "IMAGE")], outputs=[("images", "IMAGE")], props={"comparer_mode": "Slide"}, color=OUT)
link(grain, 0, cmp_, "image_a"); link(up, 0, cmp_, "image_b")

w.note((20, 480), """
## How to use
1. Describe the shot in **✍ Your prompt**. Be specific about the face: eye colour, moles, freckles, expression, light in the eyes.
2. Press **Run**. The first run loads 35 GB into the GPU, so it takes a few minutes. Later runs are fast.
3. You get three images:
   - **1 · Raw** - the first pass, saved to `Lestat/Image_raw`
   - **2 · After detail pass** - upscaled x1.5 with re-drawn skin detail
   - **★ 3 · FINAL** - after skin, colour and grain, saved to `Lestat/Image`
4. **Before / after** compares the final image with the plain upscale.

**New take:** the seed in *First Pass · Seed* changes on every run. Set it to `fixed` to keep a result and tweak only the finishing.
**Your character LoRA:** add it in the LoRA box at 0.8-1.0.
**Too smooth / plastic?** Lower the turbo LoRA to 0.35-0.45.
**Detail pass too weak or too strong?** *Detail Pass · Steps & denoise*: 0.2 = subtle, 0.35 = strong.
**Prompt Enhancer:** set the switch to `true` and check *Final prompt*.
**Clean look:** turn **Final Polish** off in *Section switches*.
""", """
## איך משתמשים
1. כותבים את התמונה בתיבה **✍ Your prompt**. כדאי לפרט את הפנים: צבע עיניים, נקודות חן, נמשים, הבעה, והאור בעיניים.
2. לוחצים **Run**. ההרצה הראשונה טוענת 35GB לכרטיס, ולוקחת כמה דקות. ההרצות הבאות מהירות.
3. מקבלים שלוש תמונות:
   - **1 · Raw**: המעבר הראשון. נשמרת בתיקייה Lestat/Image_raw.
   - **2 · After detail pass**: הגדלה פי 1.5, עם פרטי עור שנוצרו מחדש.
   - **★ 3 · FINAL**: אחרי עור, צבע וגרעין. נשמרת בתיקייה Lestat/Image.
4. בחלון **Before / after** גוררים את הפס כדי להשוות את התוצאה הסופית להגדלה הרגילה.

**תמונה אחרת:** ה-Seed בצומת First Pass · Seed משתנה בכל הרצה. כדי לשמור תוצאה ולשנות רק את העיבוד, מעבירים אותו ל-fixed.
**ה-LoRA של הדמות שלך:** מוסיפים אותו בתיבת ה-LoRA, בעוצמה 0.8 עד 1.0.
**העור חלק מדי או "פלסטיק":** מורידים את ה-LoRA של Turbo לעוצמה 0.35 עד 0.45.
**מעבר הפרטים חלש או חזק מדי:** בצומת Detail Pass · Steps & denoise. ‏0.2 עדין, ו-0.35 חזק.
**משפר הפרומפטים:** מעבירים את המתג ל-true, ובודקים את התוצאה בחלון Final prompt.
**מראה נקי, בלי עיבוד:** מכבים את Final Polish בחלון Section switches.
""", "Start here · התחל כאן", size=(660, 900))

w.group("1 · Models", (0, 0, 700, 1420), "models")
w.group("2 · Control Panel", (720, 0, 840, 640), "control")
w.group("3 · Prompt Enhancer", (720, 660, 840, 500), "control")
w.group("4 · First Pass", (1650, 0, 1050, 760), "generate")
w.group("5 · Mask Person", (1650, 780, 1050, 560), "finish")
w.group("6 · Upscaler", (2720, 0, 380, 600), "refine")
w.group("7 · Detail Pass + Colour", (3120, 0, 1010, 1240), "refine")
w.group("8 · Final Polish", (4160, 0, 1300, 960), "finish")
w.group("9 · Output", (5480, 0, 1190, 820), "output")
w.save(PATH)
check(PATH)
