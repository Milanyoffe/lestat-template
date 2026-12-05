"""Lestat Dataset Generator (Qwen-Image-Edit 2511, Apache-2.0).
Run: python build_dataset_generator.py ../workflows/lestat_dataset_generator.json

One reference face (+ optional body reference) -> 24 varied, captioned shots of the same
fictional person, ready for character-LoRA training. One shot per run: set the run count
next to Run to 24 and the shot number counts 1..24 by itself.
"""
import json
import sys
from wf import Workflow, HERO, OUT, check

PATH = sys.argv[1]
w = Workflow("dataset-generator", "1.0.0")
node, link = w.node, w.link

# (prompt, caption). Prompts describe the shot only; identity comes from the reference images.
# Captions describe what changes between images (never the face), which is what LoRA training needs.
SHOTS = [
    ("Front-facing close-up studio portrait, head straight and level, neutral relaxed expression, looking into the camera. Soft even studio light, plain light grey background. Framed from the upper shoulders up. Plain black tank top.",
     "close-up portrait, front view, neutral expression, plain grey studio background, black tank top"),
    ("Close-up studio portrait with the head turned 45 degrees to her left, eyes to the camera, neutral expression. Soft even studio light, plain light grey background, shoulders up. Plain black tank top.",
     "close-up portrait, three-quarter view facing left, neutral expression, grey studio background, black tank top"),
    ("Close-up studio portrait with the head turned 45 degrees to her right, eyes to the camera, soft neutral expression. Soft even studio light, plain light grey background, shoulders up. Plain black tank top.",
     "close-up portrait, three-quarter view facing right, neutral expression, grey studio background, black tank top"),
    ("True side profile facing left, 90 degrees, neutral expression, shoulders up. Soft even studio light, plain light grey background. Plain black tank top.",
     "close-up side profile facing left, grey studio background, black tank top"),
    ("True side profile facing right, 90 degrees, calm expression, shoulders up. Soft even studio light, plain light grey background. Plain black tank top.",
     "close-up side profile facing right, grey studio background, black tank top"),
    ("Close-up from behind, she looks back over her left shoulder straight at the camera with a slight smile. Soft studio light, plain light grey background.",
     "close-up, looking back over the shoulder, slight smile, grey studio background"),
    ("Front close-up portrait, a big genuine smile showing teeth, eyes slightly squinting with joy. Soft studio light, plain light grey background, shoulders up. Plain black tank top.",
     "close-up portrait, big smile showing teeth, grey studio background, black tank top"),
    ("Close-up portrait, she laughs naturally with her head tilted slightly back, candid moment. Soft studio light, plain light grey background.",
     "close-up portrait, laughing, head tilted back, grey studio background"),
    ("Close-up portrait, a soft sultry gaze into the camera, lips slightly parted, chin slightly lowered. Warm low-key light from one side, dark background, bright catchlight in the eyes.",
     "close-up portrait, sultry gaze, lips parted, warm side light, dark background"),
    ("Low-angle close-up, camera below her chin looking up, she looks down into the lens with a confident expression. Bright daylight, clear blue sky behind her.",
     "low-angle close-up, looking down at the camera, confident expression, blue sky background"),
    ("High-angle selfie, arm extended, she looks up into the phone camera with a playful smile. Bright window light, cozy bedroom softly blurred behind her.",
     "high-angle selfie, looking up, playful smile, bedroom background, window light"),
    ("Extreme close-up of her eyes and the upper half of her face, every pore, eyelash and natural skin mark visible, bright catchlights in the eyes. Soft daylight.",
     "extreme close-up of the eyes and upper face, detailed skin, catchlights, soft daylight"),
    ("Half-body photo, white ribbed tank top and light blue jeans, standing by a large window, relaxed pose, soft natural daylight, minimal bright apartment.",
     "half-body, white tank top and jeans, standing by a window, natural daylight, bright apartment"),
    ("Half-body studio photo in a black lace bralette, arms relaxed, calm confident look into the camera. Soft studio light, plain light grey background.",
     "half-body, black lace bralette, studio light, grey background"),
    ("Full-body photo standing straight facing the camera, arms relaxed, in a fitted black bodysuit, barefoot. Soft even studio light, plain light grey background, whole body in frame head to toe.",
     "full body, front view, standing, fitted black bodysuit, barefoot, grey studio background"),
    ("Full-body side view standing in a simple black bikini, relaxed posture, whole body in frame head to toe. Soft studio light, plain light grey background.",
     "full body, side view, standing, black bikini, grey studio background"),
    ("Full-body view from behind in a simple black bikini, she looks back over her shoulder at the camera, whole body in frame. Soft studio light, plain light grey background.",
     "full body, back view, looking over the shoulder, black bikini, grey studio background"),
    ("Sitting cross-legged on an unmade bed in an oversized white shirt, messy hair, sleepy smile, soft warm morning light through sheer curtains.",
     "sitting on a bed, oversized white shirt, messy hair, sleepy smile, morning light"),
    ("Mirror selfie in a gym, black sports bra and leggings, phone covering part of the frame but not her face, bright gym lights.",
     "mirror selfie, gym, black sports bra and leggings, holding a phone"),
    ("Medium shot outdoors at golden hour, light summer sundress, wind in her hair, warm backlight with a soft glow around her hair, natural smile.",
     "medium shot, golden hour, summer sundress, wind in the hair, warm backlight, smiling"),
    ("Night party photo with direct on-camera flash, black satin mini dress, holding a cocktail glass, slightly blurred city lights behind her.",
     "night photo, direct flash, black satin dress, holding a cocktail, city lights background"),
    ("Selfie in the driver's seat of a car, seatbelt on, soft daylight from the side window, relaxed smile, casual hoodie.",
     "car selfie, driver's seat, hoodie, side window daylight, relaxed smile"),
    ("Top-down photo of her lying on white bed sheets in a matching white lace lingerie set, hair spread out, soft diffused daylight, calm gaze into the camera.",
     "top-down view, lying on white sheets, white lace lingerie, soft daylight"),
    ("Full-body photo walking on a sandy beach toward the camera in a white bikini, midday sun, turquoise sea behind her, candid moment.",
     "full body, walking on a beach, white bikini, midday sun, sea background"),
]
assert len(SHOTS) == 24
shots_json = json.dumps({**{str(i + 1): p for i, (p, _) in enumerate(SHOTS)},
                         **{f"c{i + 1}": c for i, (_, c) in enumerate(SHOTS)}}, indent=1, ensure_ascii=False)

PROMPT_TEMPLATE = ("Picture 1 is the reference for her face, hair and skin. Picture 2 is the reference for her body shape "
                   "and proportions. Keep exactly the same person. {b} New photo: {a} Photorealistic, natural skin texture, "
                   "real camera photo.")

w.title("LESTAT  ·  Dataset Generator", width=1500)

# 1. Models
unet = node("UNETLoader", (20, 50), ["qwen_image_edit_2511_fp8mixed.safetensors", "default"], "Qwen-Image-Edit 2511 (fp8)", size=(330, 100),
            outputs=[("MODEL", "MODEL")])
light = node("LoraLoaderModelOnly", (20, 190), ["Qwen-Image-Edit-2511-Lightning-8steps-V1.0-bf16.safetensors", 1], "Lightning (8 steps)",
             size=(330, 100), inputs=[("model", "MODEL")], outputs=[("MODEL", "MODEL")])
link(unet, 0, light, "model")
user_lora = node("Power Lora Loader (rgthree)", (20, 320), [{}, {"type": "PowerLoraLoaderHeaderWidget"}, {}, ""], "Extra LoRAs (optional)",
                 size=(330, 120), inputs=[("model", "MODEL", "o"), ("clip", "CLIP", "o")], outputs=[("MODEL", "MODEL"), ("CLIP", "CLIP")],
                 props={"Show Strengths": "Single Strength"})
link(light, 0, user_lora, "model")
shift = node("ModelSamplingAuraFlow", (20, 470), [3], "Shift (3)", size=(330, 70), inputs=[("model", "MODEL")], outputs=[("MODEL", "MODEL")])
link(user_lora, 0, shift, "model")
clip = node("CLIPLoader", (380, 50), ["qwen_2.5_vl_7b_fp8_scaled.safetensors", "qwen_image", "default"], "Text encoder (Qwen2.5-VL 7B)",
            size=(320, 130), outputs=[("CLIP", "CLIP")])
vae = node("VAELoader", (380, 220), ["qwen_image_vae.safetensors"], "VAE", size=(320, 70), outputs=[("VAE", "VAE")])

# 2. References + character
face = node("LoadImage", (760, 50), ["example.png", "image"], "📷 Picture 1 · Face reference", size=(320, 400),
            outputs=[("IMAGE", "IMAGE"), ("MASK", "MASK")], color=HERO)
body = node("LoadImage", (1100, 50), ["example.png", "image"], "📷 Picture 2 · Body reference", size=(320, 400),
            outputs=[("IMAGE", "IMAGE"), ("MASK", "MASK")], color=HERO)
desc = node("PrimitiveStringMultiline", (760, 480),
            ["Fictional 24 year old woman, honey-blonde wavy hair, hazel eyes, a small mole above the upper lip, light freckles across the nose, slim athletic build."],
            "✍ Character description", size=(660, 160), outputs=[("STRING", "STRING")], color=HERO)
trigger = node("PrimitiveString", (760, 670), ["ohwx woman"], "✍ Trigger word (for captions)", size=(660, 70), outputs=[("STRING", "STRING")], color=HERO)

# 3. Shot picker
shot = node("PrimitiveInt", (1480, 50), [1, "increment"], "Shot number (1-24, counts up)", size=(320, 90), outputs=[("INT", "INT")], color=HERO)
shots = node("PrimitiveStringMultiline", (1480, 170), [shots_json], "Shot list (edit freely)", size=(560, 600), outputs=[("STRING", "STRING")])
key_p = node("StringFormat", (1830, 50), ["{a}"], "Key: prompt", size=(210, 60), inputs=[("values.a", "*", "o", "a"), ("values.b", "*", "o", "b")],
             outputs=[("STRING", "STRING")])
key_c = node("StringFormat", (1830, 120), ["c{a}"], "Key: caption", size=(210, 60), inputs=[("values.a", "*", "o", "a"), ("values.b", "*", "o", "b")],
             outputs=[("STRING", "STRING")])
key_p["flags"] = key_c["flags"] = {"collapsed": True}
link(shot, 0, key_p, "values.a"); link(shot, 0, key_c, "values.a")
get_p = node("JsonExtractString", (2070, 50), ["", ""], "This shot", size=(300, 100),
             inputs=[("json_string", "STRING", "w"), ("key", "STRING", "w")], outputs=[("STRING", "STRING")])
get_c = node("JsonExtractString", (2070, 180), ["", ""], "This caption", size=(300, 100),
             inputs=[("json_string", "STRING", "w"), ("key", "STRING", "w")], outputs=[("STRING", "STRING")])
link(shots, 0, get_p, "json_string"); link(key_p, 0, get_p, "key")
link(shots, 0, get_c, "json_string"); link(key_c, 0, get_c, "key")
full = node("StringFormat", (2070, 310), [PROMPT_TEMPLATE], "Full prompt", size=(300, 200),
            inputs=[("values.a", "*", "o", "a"), ("values.b", "*", "o", "b"), ("values.c", "*", "o", "c")], outputs=[("STRING", "STRING")])
link(get_p, 0, full, "values.a"); link(desc, 0, full, "values.b")
cap = node("StringFormat", (2070, 540), ["{a}, {b}"], "Caption = trigger + shot", size=(300, 100),
           inputs=[("values.a", "*", "o", "a"), ("values.b", "*", "o", "b"), ("values.c", "*", "o", "c")], outputs=[("STRING", "STRING")])
link(trigger, 0, cap, "values.a"); link(get_c, 0, cap, "values.b")
show = node("PreviewAny", (2070, 670), None, "Prompt sent to the model", size=(300, 160), inputs=[("source", "*")])
link(full, 0, show, "source")

# 4. Generate
pos = node("TextEncodeQwenImageEditPlus", (2440, 50), [""], "Encode prompt + both pictures", size=(320, 200),
           inputs=[("clip", "CLIP"), ("vae", "VAE", "o"), ("image1", "IMAGE", "o"), ("image2", "IMAGE", "o"), ("image3", "IMAGE", "o"),
                   ("prompt", "STRING", "w")], outputs=[("CONDITIONING", "CONDITIONING")])
link(clip, 0, pos, "clip"); link(vae, 0, pos, "vae"); link(face, 0, pos, "image1"); link(body, 0, pos, "image2"); link(full, 0, pos, "prompt")
neg = node("ConditioningZeroOut", (2440, 280), None, "No negative (cfg 1)", size=(320, 50), inputs=[("conditioning", "CONDITIONING")],
           outputs=[("CONDITIONING", "CONDITIONING")])
link(pos, 0, neg, "conditioning")
lat = node("EmptySD3LatentImage", (2440, 360), [1104, 1472, 1], "Size (1104x1472 = 3:4)", size=(320, 130), outputs=[("LATENT", "LATENT")], color=HERO)
ks = node("KSampler", (2790, 50), [12345, "randomize", 8, 1, "euler", "simple", 1], "Sample (8 steps)", size=(320, 270),
          inputs=[("model", "MODEL"), ("positive", "CONDITIONING"), ("negative", "CONDITIONING"), ("latent_image", "LATENT")],
          outputs=[("LATENT", "LATENT")], color=HERO)
link(shift, 0, ks, "model"); link(pos, 0, ks, "positive"); link(neg, 0, ks, "negative"); link(lat, 0, ks, "latent_image")
dec = node("VAEDecode", (2790, 350), None, "Decode", size=(320, 50), inputs=[("samples", "LATENT"), ("vae", "VAE")], outputs=[("IMAGE", "IMAGE")])
link(ks, 0, dec, "samples"); link(vae, 0, dec, "vae")

# 5. Output
pv = node("PreviewImage", (3180, 50), None, "★ This shot", size=(520, 700), inputs=[("images", "IMAGE")], color=OUT)
link(dec, 0, pv, "images")
ds = node("SaveImageTextDataSetToFolder", (3180, 780), ["Lestat_Dataset", "shot", "increment"], "Save image + caption (.png + .txt)",
          size=(520, 140), inputs=[("images", "IMAGE"), ("texts", "STRING", "o")])
link(dec, 0, ds, "images"); link(cap, 0, ds, "texts")

w.note((20, 600), """
## What it does
From one face picture (+ one body picture) it makes **24 different photos of the same fictional person**: angles, expressions, outfits, light and places. Each photo is saved with a matching caption file, ready for training a character LoRA.

## How to use
1. **Picture 1:** a clear, sharp, front-facing face photo of your character (make it with the Image Generator).
2. **Picture 2:** a full-body photo of the same character. No body photo? Load the face photo here too.
3. **Character description:** 1-2 lines - hair, eyes, moles, freckles, build. It helps the model keep small details.
4. **Trigger word:** the word you will use in training, e.g. `ohwx woman`.
5. Set **Shot number** to 1. Set the run count next to **Run** to **24** and press Run.
6. Files go to `output/Lestat_Dataset`: one `.png` + one `.txt` with the same name per shot.

**Redo one shot:** set Shot number to it and run once. **Change the list:** edit *Shot list*: keys `"1"`-`"24"` are prompts, `"c1"`-`"c24"` are captions.

**Before training:** delete every image where the face drifted. 15-20 good images beat 24 mixed ones.

Model: Qwen-Image-Edit 2511 (Apache-2.0) with the Lightning 8-step LoRA. All characters are fictional adults; never use a photo of a real person as a reference.
""", """
## מה זה עושה
‏מתמונת פנים אחת, ועוד תמונת גוף אחת, נוצרות **24 תמונות שונות של אותה דמות בדויה**: זוויות, הבעות, בגדים, תאורה ומקומות. ‏כל תמונה נשמרת עם קובץ תיאור משלה, מוכנה לאימון LoRA של דמות.

## איך משתמשים
1. **Picture 1:** תמונת פנים חדה וברורה של הדמות, מקדימה. ‏אפשר להכין אותה ב-Image Generator.
2. **Picture 2:** תמונת גוף מלא של אותה דמות. ‏אם אין, טוענים כאן שוב את תמונת הפנים.
3. **Character description:** שורה או שתיים: שיער, עיניים, נקודות חן, נמשים ומבנה גוף. ‏זה עוזר למודל לשמור על פרטים קטנים.
4. **Trigger word:** המילה שתשמש באימון, למשל ohwx woman.
5. מכניסים 1 בצומת **Shot number**. ‏ליד הכפתור **Run** מכניסים **24** במספר ההרצות, ולוחצים Run.
6. הקבצים נשמרים בתיקייה output/Lestat_Dataset: תמונה וקובץ תיאור לכל צילום, עם אותו שם.

**ליצור צילום אחד מחדש:** מכניסים את המספר שלו ב-Shot number, ומריצים פעם אחת.
**לשנות את הרשימה:** עורכים את Shot list. ‏המפתחות 1 עד 24 הם הפרומפטים, והמפתחות c1 עד c24 הם התיאורים.

**לפני אימון:** מוחקים כל תמונה שבה הפנים השתנו. ‏15 עד 20 תמונות טובות עדיפות על 24 מעורבבות.

‏המודל הוא Qwen-Image-Edit 2511, ברישיון Apache-2.0, עם LoRA של Lightning ל-8 צעדים. ‏כל הדמויות בדויות ובגירות. ‏לעולם לא משתמשים בתמונה של אדם אמיתי כתמונת ייחוס.
""", "Start here · התחל כאן", size=(700, 1060))

w.group("1 · Models", (0, 0, 720, 1700), "models")
w.group("2 · Your Character", (740, 0, 700, 760), "control")
w.group("3 · Shot Picker", (1460, 0, 930, 860), "control")
w.group("4 · Generate", (2420, 0, 710, 520), "generate")
w.group("5 · Output", (3160, 0, 560, 940), "output")
w.save(PATH, scale=0.3)
check(PATH)
