
import requests
import subprocess
import re
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageOps
from gtts import gTTS

# =====================================
# 基本設定
# =====================================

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
    "User-Agent": "HistoryShortsBot/1.0 (educational video project)"
}

# =====================================
# フォント
# =====================================

def get_font(size):
    paths = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"
    ]

    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


# =====================================
# 画像取得
# =====================================

def get_image():
    print("歴史画像を検索中...")

    api = "https://commons.wikimedia.org/w/api.php"

    searches = [
        "Roman Forum ancient Rome",
        "Colosseum Rome",
        "Ancient Roman ruins",
        "Roman Empire architecture",
        "Roman ancient city"
    ]

    for keyword in searches:
        print("検索:", keyword)

        params = {
            "action": "query",
            "generator": "search",
            "gsrsearch": keyword,
            "gsrnamespace": 6,
            "gsrlimit": 30,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1200,
            "format": "json"
        }

        try:
            response = requests.get(
                api,
                params=params,
                headers=HEADERS,
                timeout=30
            )
            response.raise_for_status()

            pages = response.json().get(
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

                license_lower = license_name.lower()

                allowed = (
                    "public domain" in license_lower
                    or "cc0" in license_lower
                    or "cc by" in license_lower
                )

                # 商用利用や編集が制限される画像は除外
                if not allowed:
                    continue

                if "nc" in license_lower or "nd" in license_lower:
                    continue

                url = info.get("thumburl") or info.get("url")

                if not url:
                    continue

                try:
                    image_response = requests.get(
                        url,
                        headers=HEADERS,
                        timeout=30
                    )
                    image_response.raise_for_status()

                    with Image.open(
                        BytesIO(image_response.content)
                    ) as img:
                        img.verify()

                    with Image.open(
                        BytesIO(image_response.content)
                    ) as img:
                        img.convert("RGB").save(
                            OUT / "history.jpg",
                            quality=95
                        )

                    artist = metadata.get(
                        "Artist", {}
                    ).get("value", "Unknown")

                    source = info.get(
                        "descriptionurl", ""
                    )

                    (OUT / "attribution.txt").write_text(
                        f"Title: {page['title']}\n"
                        f"Artist: {artist}\n"
                        f"License: {license_name}\n"
                        f"Source: {source}\n",
                        encoding="utf-8"
                    )

                    print("画像取得成功!")
                    print(page["title"])
                    return

                except Exception as error:
                    print("画像スキップ:", error)

        except Exception as error:
            print("検索エラー:", error)

    raise RuntimeError(
        "画像を取得できませんでした。"
        "ネットワークまたはWikimedia Commonsを確認してください。"
    )


# =====================================
# 画像デザイン
# =====================================

def wrap_text(draw, text, font, max_width):
    lines = []
    current = ""

    for char in text:
        test = current + char

        if draw.textbbox(
            (0, 0), test, font=font
        )[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = char

    if current:
        lines.append(current)

    return "\n".join(lines)


def make_slide(sentence, index):
    print("画像デザイン:", index + 1)

    img = Image.open(
        OUT / "history.jpg"
    ).convert("RGB")

    img = ImageOps.fit(
        img,
        (1080, 1920),
        method=Image.Resampling.LANCZOS
    )

    overlay = Image.new(
        "RGBA",
        img.size,
        (0, 0, 0, 105)
    )

    img = Image.alpha_composite(
        img.convert("RGBA"),
        overlay
    )

    draw = ImageDraw.Draw(img)

    title_font = get_font(68)
    caption_font = get_font(57)

    # 上部タイトル
    title = wrap_text(
        draw,
        TITLE,
        title_font,
        950
    )

    draw.multiline_text(
        (65, 150),
        title,
        font=title_font,
        fill="white",
        stroke_width=3,
        stroke_fill="black",
        spacing=20
    )

    # 下部字幕
    caption = wrap_text(
        draw,
        sentence,
        caption_font,
        920
    )

    bbox = draw.multiline_textbbox(
        (0, 0),
        caption,
        font=caption_font,
        spacing=22,
        stroke_width=2
    )

    text_height = bbox[3] - bbox[1]

    y = 1500 - text_height // 2

    draw.rounded_rectangle(
        (35, y - 45, 1045, y + text_height + 55),
        radius=30,
        fill=(0, 0, 0, 175)
    )

    draw.multiline_text(
        (80, y),
        caption,
        font=caption_font,
        fill="white",
        stroke_width=2,
        stroke_fill="black",
        spacing=22
    )

    path = OUT / f"slide_{index:02}.jpg"

    img.convert("RGB").save(
        path,
        quality=95
    )

    return path


# =====================================
# ナレーション生成
# =====================================

def make_audio(index, sentence):
    print("ナレーション:", index + 1)

    path = OUT / f"voice_{index:02}.mp3"

    tts = gTTS(
        text=sentence,
        lang="ja",
        slow=False
    )

    tts.save(str(path))

    return path


# =====================================
# 動画生成
# =====================================

def make_clip(index, image_path, audio_path):
    print("動画作成:", index + 1)

    output = OUT / f"clip_{index:02}.mp4"

    subprocess.run([
        "ffmpeg",
        "-y",
        "-loop", "1",
        "-framerate", "30",
        "-i", str(image_path),
        "-i", str(audio_path),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "stillimage",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(output)
    ], check=True)

    return output


# =====================================
# 動画結合
# =====================================

def combine_clips(clips):
    print("動画を結合中...")

    concat_file = OUT / "concat.txt"

    lines = []

    for clip in clips:
        lines.append(
            f"file '{clip.name}'"
        )

    concat_file.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    final_video = OUT / "video.mp4"

    subprocess.run([
        "ffmpeg",
        "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(final_video)
    ], check=True, cwd=str(OUT))

    print("動画完成!")
    print("保存先:", final_video)


# =====================================
# メイン処理
# =====================================

def main():
    print("============================")
    print("HISTORY SHORTS BOT START")
    print("============================")

    # 1. 画像取得
    get_image()

    clips = []

    # 2. 各文章の動画を作成
    for index, sentence in enumerate(SCRIPT):

        image_path = make_slide(
            sentence,
            index
        )

        audio_path = make_audio(
            index,
            sentence
        )

        clip = make_clip(
            index,
            image_path,
            audio_path
        )

        clips.append(clip)

    # 3. 全動画を結合
    combine_clips(clips)

    print("============================")
    print("ALL COMPLETED!")
    print("output/video.mp4")
    print("============================")


if __name__ == "__main__":
    main()
