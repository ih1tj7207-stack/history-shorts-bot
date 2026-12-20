
import requests
import subprocess
from pathlib import Path
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont, ImageOps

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

HEADERS = {
    "User-Agent": "HistoryShortsBot/1.0 (educational project)"
}


def get_image():
    print("歴史画像を検索中...")

    api = "https://commons.wikimedia.org/w/api.php"

    params = {
        "action": "query",
        "list": "search",
        "srsearch": "Roman Forum ancient Rome",
        "srnamespace": 6,
        "srlimit": 30,
        "format": "json"
    }

    response = requests.get(
        api, params=params,
        headers=HEADERS, timeout=30
    )
    response.raise_for_status()

    results = response.json().get(
        "query", {}
    ).get("search", [])

    for item in results:
        image_data = requests.get(
            api,
            params={
                "action": "query",
                "titles": item["title"],
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "iiurlwidth": 1080,
                "format": "json"
            },
            headers=HEADERS,
            timeout=30
        )
        image_data.raise_for_status()

        pages = image_data.json().get(
            "query", {}
        ).get("pages", {})

        for page in pages.values():
            infos = page.get("imageinfo", [])
            if not infos:
                continue

            info = infos[0]
            metadata = info.get("extmetadata", {})

            license_name = metadata.get(
                "LicenseShortName", {}
            ).get("value", "")

            allowed = (
                "Public domain" in license_name
                or "CC0" in license_name
                or "CC BY" in license_name
            )

            if not allowed:
                continue

            url = info.get("thumburl") or info.get("url")
            if not url:
                continue

            try:
                image = requests.get(
                    url, headers=HEADERS, timeout=30
                )
                image.raise_for_status()

                path = OUT / "history.jpg"
                path.write_bytes(image.content)

                with Image.open(path) as im:
                    im.verify()

                artist = metadata.get(
                    "Artist", {}
                ).get("value", "Unknown")

                source = info.get(
                    "descriptionurl", ""
                )

                (OUT / "attribution.txt").write_text(
                    f"Title: {item['title']}\n"
                    f"Artist: {artist}\n"
                    f"License: {license_name}\n"
                    f"Source: {source}\n",
                    encoding="utf-8"
                )

                print("画像取得成功")
                return

            except Exception as error:
                print("画像をスキップ:", error)

    raise RuntimeError("利用可能な歴史画像が見つかりません")


def make_audio():
    print("ナレーション生成中...")

    text = "".join(SCRIPT)

    tts = gTTS(
        text=text,
        lang="ja",
        slow=False
    )

    tts.save(str(OUT / "voice.mp3"))


def make_image():
    print("画像を加工中...")

    img = Image.open(
        OUT / "history.jpg"
    ).convert("RGB")

    img = ImageOps.fit(
        img,
        (1080, 1920),
        method=Image.Resampling.LANCZOS
    )

    overlay = Image.new(
        "RGBA", img.size, (0, 0, 0, 105)
    )

    img = Image.alpha_composite(
        img.convert("RGBA"), overlay
    )

    draw = ImageDraw.Draw(img)

    font_path = (
        "/usr/share/fonts/opentype/noto/"
        "NotoSansCJK-Regular.ttc"
    )

    font = ImageFont.truetype(
        font_path, 65
    )

    draw.text(
        (65, 170),
        TITLE,
        font=font,
        fill="white",
        stroke_width=3,
        stroke_fill="black"
    )

    img.convert("RGB").save(
        OUT / "poster.jpg",
        quality=95
    )


def stamp(seconds):
    ms = int(seconds * 1000)

    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    seconds, ms = divmod(ms, 1000)

    return (
        f"{hours:02}:{minutes:02}:"
        f"{seconds:02},{ms:03}"
    )


def make_subtitles():
    print("字幕を作成中...")

    duration = float(
        subprocess.check_output([
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(OUT / "voice.mp3")
        ]).decode().strip()
    )

    total_chars = sum(len(s) for s in SCRIPT)
    elapsed = 0
    entries = []

    for i, sentence in enumerate(SCRIPT):
        start = elapsed

        elapsed += (
            duration * len(sentence) / total_chars
        )

        entries.append(
            f"{i+1}\n"
            f"{stamp(start)} --> {stamp(elapsed)}\n"
            f"{sentence}\n"
        )

    (OUT / "captions.srt").write_text(
        "\n".join(entries),
        encoding="utf-8"
    )


def make_video():
    print("動画を生成中...")

    subprocess.run([
        "ffmpeg",
        "-y",
        "-loop", "1",
        "-framerate", "30",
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

    print("動画完成！")


def main():
    get_image()
    make_audio()
    make_image()
    make_subtitles()
    make_video()

    print("====================")
    print("歴史Shorts生成成功！")
    print("保存先: output/video.mp4")
    print("====================")


if __name__ == "__main__":
    main()
