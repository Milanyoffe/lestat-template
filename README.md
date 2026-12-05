# ‏התבנית של Lestat ב-RunPod (עודכן 5.12.2026)

‏מסך הורדות שרץ ליד ComfyUI בתוך התבנית. ‏הוא מתקין בלחיצה את המודלים והתוספים שכל Workflow צריך, ומכניס את ה-Workflow עצמו לרשימה של ComfyUI. ‏הקוד נכתב מאפס, בלי קוד של 10sorLabs.

## ‏סעיף 1: הקבצים

```text
catalog/workflows.json        הקטלוג: מה כל Workflow צריך
launcher/app.py               השרת, Python בלבד, בלי ספריות חיצוניות
launcher/static/index.html    המסך
workflows/                    קובצי ה-Workflow שלנו
tools/                        הסקריפטים שבונים את קובצי ה-Workflow
runpod/bootstrap.sh           סקריפט ההפעלה ב-RunPod
```

## ‏סעיף 2: מה יש במסך

- ‏**Workflows:** כרטיס לכל Workflow, עם גודל, מספר מודלים ותוספים, כפתור התקנה ופס התקדמות.
- ‏**Custom models:** קישור ישיר ובחירת תיקייה. ‏למשל ה-LoRA של הדמות.
- ‏**Custom nodes:** קישור GitHub של תוסף. ‏מותקן עם הדרישות שלו.
- ‏**Settings:** מפתח HuggingFace ומפתח Civitai של הלקוח. ‏נשמרים רק בשרת שלו.
- ‏**Activity:** תור ההורדות, מהירות, ביטול, וכפתור הפעלה מחדש של ComfyUI אחרי התקנת תוספים.

## ‏סעיף 3: איך זה עובד בפנים

- ‏**הורדה:** קובץ זמני שממשיך מאיפה שעצר, בדיקת גודל, בדיקת SHA-256 כשהיא בקטלוג, ורק אז שם סופי. ‏קובץ פגום נמחק.
- ‏**מפתחות:**
  - ‏המפתח של HuggingFace נשלח רק ל-HuggingFace. ‏אם יש הפניה לשרת אחר, המפתח לא עובר.
  - ‏המפתח של Civitai עובר בכתובת הבקשה הראשונה בלבד, כי שרת האחסון שלהם דוחה כותרת הרשאה.
- ‏**Workflow:** בסוף ההתקנה הקובץ מועתק לתיקייה הזו, ומופיע ב-ComfyUI תחת Workflows:

```text
ComfyUI/user/default/workflows/
```

- ‏**הגנות:** רק קישורי https, רק תיקיות מהרשימה, רק קישורי GitHub לתוספים.
- ‏**מצב דמו:** הדגל demo מדמה הורדות, ולא כותב כלום לדיסק. ‏ככה הוא רץ במחשב, בפורט 8793.
- ‏**עדכונים:** בכל הפעלה של שרת, הסקריפט מושך את הגרסה האחרונה מ-GitHub. ‏Workflow חדש מגיע ללקוחות בלי לבנות תמונה מחדש.

## ‏סעיף 4: הקמה לבדיקה ראשונה ב-RunPod

‏שלב א, בלי תמונת Docker משלנו: התמונה הרשמית של RunPod, ועוד הסקריפט שלנו.

1. ‏**מאגר GitHub ציבורי:**
   - ‏בחשבון האישי של מילן. ‏זו החלטה מ-5.12.2026: לקוחות Lestat יראו את שם המשתמש בשורת ההפעלה של התבנית, ולקוחות Netborn לא נחשפים אליו.
   - ‏יוצרים מאגר ציבורי ריק בשם lestat-template, ומעלים אליו את התוכן של התיקייה template/lestat, כך שהקטלוג נמצא בשורש:

```text
catalog/  launcher/  workflows/  runpod/  README.md
```

2. ‏**התבנית ב-RunPod:** בתפריט My Templates יוצרים תבנית חדשה:

| ‏שדה | ‏ערך |
|---|---|
| ‏Container Image | ‏runpod/comfyui:3.0.0-comfyuiv0.45.0-cuda12.8 |
| ‏Container Disk | ‏30GB |
| ‏Volume Disk | ‏150GB, בנתיב workspace/ |
| ‏HTTP Ports | ‏8188, 3000, 8888 |

   - ‏**שדה Container Start Command לא עובד בתמונה הזו.** ‏נבדק ב-5.12.2026: הפקודה של התמונה קבועה, והיא מתעלמת מהשדה. ‏עד שתהיה לנו תמונה משלנו, מריצים את הסקריפט ידנית, ב-Web Terminal של השרת:

```text
curl -fsSL https://raw.githubusercontent.com/Milanyoffe/lestat-template/main/runpod/bootstrap.sh -o /tmp/lestat.sh && LESTAT_MANUAL=1 bash /tmp/lestat.sh
```

   - ‏משתני סביבה:

```text
LESTAT_REPO=https://github.com/Milanyoffe/lestat-template.git
CIVITAI_TOKEN=<המפתח שלך, בתור RunPod Secret>
COMFYUI_PASSWORD=<סיסמה של 12 תווים לפחות, בתור RunPod Secret>
```

   - ‏**חובה:** בלי COMFYUI_PASSWORD, התמונה הרשמית לא מפעילה את ComfyUI בכלל. ‏נבדק ב-5.12.2026.

3. ‏**כרטיס מסך:** לפחות 48GB, למשל L40S או A6000, כי Krea 2 Raw שוקל 26GB. ‏בכרטיס עם 24GB מחליפים בקטלוג לגרסת fp8.
4. ‏**הבדיקה:**
   - ‏פותחים את פורט 3000 ולוחצים Install על Image Generator. ‏ההורדה היא 40.5GB.
   - ‏מפעילים מחדש את ComfyUI, כדי שיטען את התוספים החדשים.
   - ‏פותחים את פורט 8188, ואת Workflows ואז lestat_image_generator.
   - ‏מריצים עם הפרומפט וה-Seed שבחרנו להשוואה.

## ‏סעיף 5: מה נבדק ומה לא ⚠️

- ‏**נבדק בשרת, 5.12.2026:**
  - ‏הנתיב של ComfyUI הוא runpod-slim/ComfyUI, וה-venv הוא venv-cu128.
  - ‏התמונה מריצה ComfyUI על פורט פנימי 18188, מאחורי סיסמה על פורט 8188.
  - ‏התוסף KJNodes כבר מותקן בתמונה.
- ‏**נבדק מתוך הקוד של התמונה:** אין בה .git ל-ComfyUI. ‏לכן הסקריפט מעדכן לגרסה 0.47.3 מקובץ הגרסה ב-GitHub.
- ‏**הפעלה מחדש של ComfyUI:** הסקריפט יוצר את restart_comfy.sh, וכפתור Restart ב-Installer מריץ אותו. ‏לא עוצרים את השרת, כי עצירה עלולה לשחרר את הכרטיס. ‏עוד לא נבדק בשרת.
- ‏**רישיונות:** ‏4 ה-LoRAs מ-Civitai לא נבדקו. ‏לבדוק לפני מכירה.
- ‏**תמונת Docker משלנו:** תפתור את ההרצה הידנית. ‏שלב ה בתוכנית.

## ‏סעיף 6: ה-Workflows בקטלוג (5.12.2026)

| ‏Workflow | ‏מודל | ‏גודל | ‏מצב |
|---|---|---|---|
| ‏Image Generator | ‏Krea 2 | ‏40.5GB | ‏רץ ב-RunPod. ‏גרסה 1.2 עם תיקונים, עוד לא הורצה |
| ‏LoRA Tester | ‏Krea 2 | ‏38.8GB, אותם קבצים | ‏לא הורץ |
| ‏Dataset Generator | ‏Qwen-Image-Edit 2511 | ‏31GB | ‏לא הורץ |

- ‏**לא עורכים את קובצי ה-JSON ידנית.** ‏משנים את הסקריפט בתיקייה tools, ומריצים אותו מחדש:

```text
cd tools
python build_image_generator.py ../workflows/lestat_image_generator.json
python build_lora_tester.py ../workflows/lestat_lora_tester.json
python build_dataset_generator.py ../workflows/lestat_dataset_generator.json
```

- ‏**רישיון:** ‏Qwen-Image 2.1 ברישיון מחקר, לשימוש לא מסחרי בלבד. ‏לכן ה-Dataset Generator בנוי על Qwen-Image-Edit 2511, שהוא ברישיון Apache-2.0.
