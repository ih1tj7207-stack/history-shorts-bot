
import os
import requests
import subprocess
from pathlib import Path
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont

OUT = Path("output")
OUT.mkdir(exist_ok=True)

TITLE = "ローマ帝国はなぜ衰退した？"

SCRIPT = [
    "かつて地中海世界を支配したローマ帝国。",
    "しかし、その巨大な帝国もやがて衰退していきます。",
    "原因は一つではありません。",
    "政治の混乱、経済的な問題、そして外部からの圧力。",
    "さまざまな問題が重なっていきました。",
    "ローマ帝国の歴史は、巨大な国家であっても永遠ではないことを教えてくれます。"
]

def get_image():
    url = "https://commons.wikimedia.org/w/api.php"

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": "Roman Forum ancient Rome",
        "gsrnamespace": 6,
        "gsrlimit": 10,
        "prop": "imageinfo",
        "iiprop": "url",
        "iiurlwidth": 1080,
        "format": "json"
    }

    data = requests.get(
        url, params=params,
        headers={"User-Agent": "HistoryShortsBot/1.0"},
        timeout=30
    ).json()

    for page in data.get("query", {}).get("pages", {}).values():
        info = page.get("imageinfo", [{}])[0]
        image_url = info.get("thumburl")

        if not image_url:
            continue

        response = requests.get(image_url, timeout=30)

        if response.status_code == 200:
            path = OUT / "history.jpg"
            path.write_bytes(response.content)

            try:
                Image.open(path).verify()
                return
            except Exception:
                path.unlink(missing_ok=True)

    raise RuntimeError("画像を取得できませんでした")

def make_audio():
    text = "".join(SCRIPT)
    tts = gTTS(text=text, lang="ja")
    tts.save(str(OUT / "voice.mp3"))

def make_image():
    img = Image.open(OUT / "history.jpg").convert("RGB")

    w, h = img.size
    scale = max(1080 / w, 1920 / h)
    img = img.resize((int(w*scale), int(h*scale)))

    x = (img.width - 1080) // 2
    y = (img.height - 1920) // 2
    img = img.crop((x, y, x+1080, y+1920))

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 110))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)

    draw = ImageDraw.Draw(img)

    font = ImageFont.truetype(
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        65
    )

    draw.text(
        (65, 180), TITLE,
        font=font,
        fill="white",
        stroke_width=3,
        stroke_fill="black"
    )

    img.convert("RGB").save(OUT / "poster.jpg")

def make_subtitles():
    audio = OUT / "voice.mp3"

    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio)
    ]).decode().strip())

    total = sum(len(s) for s in SCRIPT)
    elapsed = 0
    entries = []

    def stamp(t):
        ms = int(t * 1000)
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        sec, ms = divmod(ms, 1000)
        return f"{h:02}:{m:02}:{sec:02},{ms:03}"

    for i, sentence in enumerate(SCRIPT):
        start = elapsed
        elapsed += duration * len(sentence) / total

        entries.append(
            f"{i+1}\n"
            f"{stamp(start)} --> {stamp(elapsed)}\n"
            f"{sentence}\n"
        )

    (OUT / "captions.srt").write_text(
        "\n".join(entries), encoding="utf-8"
    )

def make_video():
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(OUT / "poster.jpg"),
        "-i", str(OUT / "voice.mp3"),
        "-vf",
        "subtitles=output/captions.srt:"
        "force_style='FontName=Noto Sans CJK JP,"
        "FontSize=22,Outline=2,MarginV=180'",
        "-c:v", "libx264",
        "-tune", "stillimage",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-shortest",
        "-movflags", "+faststart",
        str(OUT / "video.mp4")
    ], check=True)

def main():
    print("画像取得中...")
    get_image()

    print("ナレーション生成中...")
    make_audio()

    print("画像加工中...")
    make_image()

    print("字幕生成中...")
    make_subtitles()

    print("動画生成中...")
    make_video()

    print("完成！ output/video.mp4")

if __name__ == "__main__":
    main()
