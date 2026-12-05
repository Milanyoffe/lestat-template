# ‏התבנית של Lestat ב-RunPod (עודכן 5.12.2026)

‏מסך הורדות שרץ ליד ComfyUI בתוך התבנית. ‏הוא מתקין בלחיצה את המודלים והתוספים שכל Workflow צריך, ומכניס את ה-Workflow עצמו לרשימה של ComfyUI. ‏הקוד נכתב מאפס, בלי קוד של 10sorLabs.

## ‏סעיף 1: הקבצים

```text
catalog/workflows.json        הקטלוג: מה כל Workflow צריך
launcher/app.py               השרת, Python בלבד, בלי ספריות חיצוניות
launcher/static/index.html    המסך
workflows/                    קובצי ה-Workflow שלנו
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

   - ‏בשדה Container Start Command שמים את השורה הזו, כמו שהיא:

```text
bash -c "curl -fsSL https://raw.githubusercontent.com/Milanyoffe/lestat-template/main/runpod/bootstrap.sh -o /tmp/lestat.sh && bash /tmp/lestat.sh || exec /start.sh"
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

## ‏סעיף 5: מה לא נבדק עדיין ⚠️

- ‏**פרטי התמונה הרשמית:** נלקחו מהתבנית של 10sorLabs שבנויה עליה, ולא נבדקו ישירות:
  - ‏הנתיב של ComfyUI.
  - ‏שם הקובץ start.sh.
  - ‏הגרסה של Python.
- ‏**גרסת ComfyUI:** ה-Workflow צריך גרסה 0.46.0 לפחות, בגלל TextGenerateV2. ‏לבדוק שהתמונה הרשמית חדשה מספיק.
- ‏**הפעלה מחדש של ComfyUI:** הפקודה תלויה בתמונה. ‏עד שנבדוק, מפעילים מחדש את השרת עצמו מ-RunPod. ‏אחר כך קובעים אותה במשתנה COMFY_RESTART_CMD.
- ‏**רישיונות:** ‏4 ה-LoRAs מ-Civitai לא נבדקו. ‏לבדוק לפני מכירה.
- ‏**תמונת Docker מלאה:** שלב ה בתוכנית. ‏בונים אותה רק אחרי שהבדיקה עוברת.
