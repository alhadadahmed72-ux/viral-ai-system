import asyncio
import json
import os
import random
import re
import subprocess
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import edge_tts
import requests
from PIL import Image, ImageDraw
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

BASE_DIR = Path(__file__).resolve().parent
WORK_DIR = BASE_DIR / "work"
OUTPUT_DIR = BASE_DIR / "output"
HISTORY_FILE = BASE_DIR / "history.json"
CONFIG_FILE = BASE_DIR / "config.json"


def load_config() -> dict:
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_history() -> list:
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_history(history: list) -> None:
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history[-100:], f, ensure_ascii=False, indent=2)


def _clean_json_response(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def generate_script_with_gemini(
    api_key: str, niche: str, language: str, num_scenes: int, history: list
) -> dict:
    clean_key = api_key.strip()
    past_titles = [item.get("title", "") for item in history[-20:]]
    avoid_text = ", ".join(past_titles) if past_titles else "لا يوجد"

    prompt = f"""
أنت صانع محتوى فيديوهات قصيرة فيرال (YouTube Shorts / TikTok / Reels).
المجال المطلوب: {niche}
اللغة والأسلوب: {language} (اكتب بأسلوب مشوّق وسريع ومناسب للسوشيال ميديا).
تجنب تكرار هذه المواضيع السابقة: {avoid_text}

المطلوب إنشاء سيناريو فيديو قصير مدته حوالي 35 إلى 45 ثانية مقسم إلى {num_scenes} مشاهد بالضبط.
أرجع النتيجة بصيغة JSON فقط بهذا الشكل:
{{
  "title": "عنوان قصير وجذاب للفيديو (أقل من 70 حرفاً)",
  "caption": "وصف قصير مشوّق للفيديو مع 5 هاشتاجات مناسبة",
  "scenes": [
    {{
      "narration": "جملة التعليق الصوتي للمشهد (قصيرة وواضحة ومناسبة للقراءة الصوتية بدون رموز غريبة)",
      "image_prompt": "Detailed English prompt for a vertical 9:16 cinematic photorealistic image matching this scene, no text, no watermark"
    }}
  ]
}}
"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.9,
        },
    }

    # قائمة الموديلات بالترتيب: يبدأ بالأحدث وينتقل للبديل تلقائياً في حال ظهور 404
    models_to_try = [
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
    ]

    last_error = None
    for model_name in models_to_try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={clean_key}"
        )
        try:
            resp = requests.post(url, json=payload, timeout=60)
            if resp.status_code == 404:
                print(f"[!] الموديل {model_name} غير متاح (404)، جاري تجربة الموديل البديل...")
                last_error = f"404 Not Found for {model_name}: {resp.text}"
                continue
            if not resp.ok:
                print(f"[!] خطأ من API ({resp.status_code}) مع {model_name}: {resp.text}")
                resp.raise_for_status()

            data = resp.json()
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(_clean_json_response(raw_text))
            print(f"[+] تم توليد السيناريو بنجاح باستخدام الموديل: {model_name}")
            return parsed

        except requests.RequestException as e:
            last_error = str(e)
            print(f"[!] فشل الاتصال بالموديل {model_name}: {e}")

    raise RuntimeError(
        f"فشل توليد السيناريو من جميع موديلات Gemini المتاحة. تأكد من صحة GEMINI_API_KEY. آخر خطأ: {last_error}"
    )


def create_fallback_image(output_path: Path, width: int, height: int, idx: int) -> None:
    palettes = [
        ((15, 23, 42), (30, 58, 138)),
        ((24, 24, 27), (88, 28, 135)),
        ((17, 24, 39), (6, 95, 70)),
        ((30, 27, 75), (15, 118, 110)),
    ]
    c1, c2 = palettes[idx % len(palettes)]
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        r = int(c1[0] + (c2[0] - c1[0]) * y / height)
        g = int(c1[1] + (c2[1] - c1[1]) * y / height)
        b = int(c1[2] + (c2[2] - c1[2]) * y / height)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    img.save(output_path, "JPEG", quality=92)


def generate_image(
    prompt: str, output_path: Path, width: int, height: int, idx: int
) -> None:
    encoded = urllib.parse.quote(prompt)
    seed = random.randint(1000, 999999)
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true&seed={seed}"
    try:
        resp = requests.get(url, timeout=60)
        if resp.status_code == 200 and len(resp.content) > 5000:
            with open(output_path, "wb") as f:
                f.write(resp.content)
            return
    except Exception as e:
        print(f"[!] تعذر تحميل الصورة للمشهد {idx + 1}، سيتم استخدام خلفية بديلة: {e}")
    create_fallback_image(output_path, width, height, idx)


async def _tts_async(text: str, voice: str, output_path: Path) -> None:
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_path))


def generate_tts(text: str, voice: str, output_path: Path) -> float:
    asyncio.run(_tts_async(text, voice, output_path))
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(output_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return max(float(out), 2.0)


def write_ass_subtitle(
    text: str, duration: float, ass_path: Path, width: int, height: int
) -> None:
    end_h = int(duration // 3600)
    end_m = int((duration % 3600) // 60)
    end_s = duration % 60
    end_str = f"{end_h}:{end_m:02d}:{end_s:05.2f}"

    # تقسيم النص لأسطر قصيرة للعرض الواضح على شاشة الموبايل
    words = text.split()
    lines = []
    current = []
    for w in words:
        current.append(w)
        if len(" ".join(current)) >= 26:
            lines.append(" ".join(current))
            current = []
    if current:
        lines.append(" ".join(current))
    formatted_text = "\\N".join(lines)

    ass_content = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Viral,Noto Sans Arabic,68,&H0000FFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.00,{end_str},Viral,,0,0,0,,{formatted_text}
"""
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass_content)


def build_scene_clip(
    image_path: Path,
    audio_path: Path,
    ass_path: Path,
    clip_path: Path,
    duration: float,
    width: int,
    height: int,
    fps: int,
) -> None:
    total_frames = int(duration * fps) + 1
    ass_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
    vf = (
        f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,"
        f"crop={width * 2}:{height * 2},"
        f"zoompan=z='min(zoom+0.0008,1.15)':d={total_frames}:s={width}x{height}:fps={fps},"
        f"ass='{ass_escaped}'"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(image_path),
        "-i",
        str(audio_path),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-t",
        f"{duration:.2f}",
        str(clip_path),
    ]
    subprocess.run(cmd, check=True)


def concat_clips(clip_paths: list, final_path: Path) -> None:
    list_file = WORK_DIR / "concat.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in clip_paths:
            f.write(f"file '{p.resolve()}'\n")
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_file),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-c:a",
        "aac",
        str(final_path),
    ]
    subprocess.run(cmd, check=True)


def upload_to_youtube(video_path: Path, title: str, description: str) -> str | None:
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        print("[!] بيانات YouTube API غير مكتملة؛ تم تخطي الرفع على يوتيوب.")
        return None

    creds = Credentials(
        token=None,
        refresh_token=refresh_token.strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id.strip(),
        client_secret=client_secret.strip(),
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": f"{title[:90]} #Shorts",
            "description": description,
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    video_id = response.get("id")
    print(f"[+] تم رفع الفيديو على YouTube Shorts بنجاح: https://youtube.com/shorts/{video_id}")
    return video_id


def upload_to_facebook_reels(video_path: Path, caption: str) -> str | None:
    page_id = os.getenv("FB_PAGE_ID")
    access_token = os.getenv("META_ACCESS_TOKEN")

    if not all([page_id, access_token]):
        print("[!] بيانات Facebook Graph API غير مكتملة؛ تم تخطي الرفع على فيسبوك.")
        return None

    page_id = page_id.strip()
    access_token = access_token.strip()

    # 1. بدء جلسة رفع Reel
    init_url = f"https://graph.facebook.com/v21.0/{page_id}/video_reels"
    init_resp = requests.post(
        init_url,
        data={"upload_phase": "start", "access_token": access_token},
        timeout=30,
    )
    init_resp.raise_for_status()
    video_id = init_resp.json()["video_id"]
    upload_url = init_resp.json()["upload_url"]

    # 2. رفع ملف الفيديو
    file_size = video_path.stat().st_size
    with open(video_path, "rb") as f:
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {access_token}",
                "offset": "0",
                "file_size": str(file_size),
            },
            data=f.read(),
            timeout=180,
        )
    up_resp.raise_for_status()

    # 3. نشر الـ Reel
    pub_resp = requests.post(
        init_url,
        data={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": access_token,
        },
        timeout=30,
    )
    pub_resp.raise_for_status()
    print(f"[+] تم نشر الفيديو كـ Facebook Reel بنجاح! Video ID: {video_id}")
    return video_id


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    config = load_config()
    history = load_history()

    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key or not gemini_key.strip():
        raise RuntimeError("يرجى إضافة GEMINI_API_KEY في GitHub Secrets أو متغيرات البيئة.")

    print("[1/5] جاري توليد الفكرة والسيناريو بالذكاء الاصطناعي...")
    script = generate_script_with_gemini(
        api_key=gemini_key,
        niche=config["niche"],
        language=config["language"],
        num_scenes=config["num_scenes"],
        history=history,
    )
    print(f"    العنوان: {script['title']}")

    clip_paths = []
    for idx, scene in enumerate(script["scenes"]):
        print(f"[2/5] جاري تجهيز المشهد {idx + 1}/{len(script['scenes'])}...")
        img_path = WORK_DIR / f"scene_{idx}.jpg"
        audio_path = WORK_DIR / f"scene_{idx}.mp3"
        ass_path = WORK_DIR / f"scene_{idx}.ass"
        clip_path = WORK_DIR / f"scene_{idx}.mp4"

        generate_image(
            scene["image_prompt"],
            img_path,
            config["video_width"],
            config["video_height"],
            idx,
        )
        duration = generate_tts(scene["narration"], config["voice"], audio_path)
        write_ass_subtitle(
            scene["narration"],
            duration,
            ass_path,
            config["video_width"],
            config["video_height"],
        )
        build_scene_clip(
            img_path,
            audio_path,
            ass_path,
            clip_path,
            duration,
            config["video_width"],
            config["video_height"],
            config["fps"],
        )
        clip_paths.append(clip_path)

    print("[3/5] جاري تجميع الفيديو النهائي...")
    final_video = OUTPUT_DIR / "viral_video.mp4"
    concat_clips(clip_paths, final_video)

    with open(OUTPUT_DIR / "caption.txt", "w", encoding="utf-8") as f:
        f.write(f"{script['title']}\n\n{script['caption']}\n")

    print("[4/5] جاري النشر التلقائي على المنصات المفعلة...")
    if config.get("upload_youtube"):
        upload_to_youtube(final_video, script["title"], script["caption"])
    if config.get("upload_facebook"):
        upload_to_facebook_reels(final_video, script["caption"])

    print("[5/5] تحديث سجل الفيديوهات لمنع التكرار...")
    history.append(
        {
            "title": script["title"],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    save_history(history)
    print("[✓] تمت العملية بنجاح!")


if __name__ == "__main__":
    main()
