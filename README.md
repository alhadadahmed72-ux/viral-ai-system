# Viral AI System (نسخة مجانية ومفتوحة المصدر)

نظام أوتوماتيك متكامل يعمل في السحابة على **GitHub Actions** (مجاناً بدون تشغيل جهازك أو موبايلك)، يقوم يومياً بـ:
1. ابتكار فكرة وسيناريو جديد غير مكرر باستخدام **Gemini AI**.
2. توليد صور رأسية احترافية (9:16) وتعليق صوتي عربي طبيعي.
3. مونتاج الفيديو تلقائياً مع حركة (Zoom) وترجمة مكتوبة على الشاشة (Captions).
4. رفعه تلقائياً على **YouTube Shorts** أو **Facebook Reels**.

---

## الحتة المطلوبة منك فقط (خطوات الإعداد لمرة واحدة)

### 1. رفع الملفات على GitHub
1. أنشئ حساباً مجانياً على [github.com](https://github.com) (يمكنك العمل من متصفح الموبايل).
2. أنشئ مستودعاً جديداً (**New Repository**) واجعله **Private** (خاص).
3. ارفع جميع الملفات الموجودة في هذا المجلد (تأكد من وجود مجلد `.github/workflows/auto_video.yml`).

### 2. استخراج مفاتيح التشغيل المجانية
- **مفتاح Gemini AI (مجاني):**
  - ادخل على [aistudio.google.com/apikey](https://aistudio.google.com/apikey) وأنشئ مفتاح API مجاني.
- **مفاتيح YouTube Shorts (مجاني):**
  - من [console.cloud.google.com](https://console.cloud.google.com) فعّل **YouTube Data API v3** وأنشئ بيانات OAuth (`Client ID` و `Client Secret`).
  - شغّل ملف `get_youtube_token.py` مرة واحدة (على جهازك أو Google Colab) للحصول على `YOUTUBE_REFRESH_TOKEN`.
- **(اختياري) للنشر على Facebook Reels:**
  - احصل على `FB_PAGE_ID` و `META_ACCESS_TOKEN` من [developers.facebook.com](https://developers.facebook.com)، واجعل `"upload_facebook": true` في ملف `config.json`.

### 3. إضافة المفاتيح في GitHub Secrets
من داخل المستودع على GitHub:
**Settings → Secrets and variables → Actions → New repository secret**

أضف المفاتيح التالية:
- `GEMINI_API_KEY`
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`
- (اختياري) `FB_PAGE_ID` و `META_ACCESS_TOKEN`

### 4. تخصيص مجالك وتشغيل المصنع
- افتح ملف `config.json` وعدّل `niche` للمجال الذي تريده (مثلاً: حقائق غريبة، قصص، نصائح لمجال عملك، إلخ).
- ادخل على تبويب **Actions** في GitHub واضغط **Run workflow** للتجربة الفورية، وبعدها سيعمل تلقائياً 5 مرات يومياً!
