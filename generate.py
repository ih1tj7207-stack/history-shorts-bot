
import json
import math
import random
import subprocess
import wave
import struct
import shutil
import re
import time
from pathlib import Path
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# 1. 基本設定
# ==========================================

ROOT = Path(__file__).parent
OUT = ROOT / "output"
WORK = ROOT / "work"
ASSETS = ROOT / "assets"

for folder in [OUT, WORK, ASSETS]:
    folder.mkdir(exist_ok=True)

W = 1080
H = 1920
FPS = 24

VOICEVOX = "http://127.0.0.1:50021"

SPEAKERS = {
    "犯人": 21,
    "パープ": 10
}

HEADERS = {
    "User-Agent": "HistoryShortsBot/2.0 (educational video project)"
}

FONT_PATHS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
]

# ==========================================
# 2. 共通関数
# ==========================================

def run(command):
    subprocess.run(command, check=True)


def get_duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])
    return float(result.decode().strip())


def get_font(size):
    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|]', "_", name)
    return name[:80] or "history"


def clean_work():
    for item in WORK.iterdir():
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)


# ==========================================
# 3. 歴史画像の自動検索
# ==========================================

def license_allowed(name):
    value = name.lower().replace(" ", "")

    if "nc" in value or "nd" in value:
        return False

    allowed = [
        "cc0",
        "publicdomain",
        "pd",
        "ccby",
        "ccbysa"
    ]

    return any(x in value for x in allowed)


def search_commons(query):
    response = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrnamespace": 6,
            "gsrlimit": 40,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1400,
            "format": "json"
        },
        headers=HEADERS,
        timeout=50
    )

    response.raise_for_status()

    pages = response.json().get(
        "query", {}
    ).get("pages", {})

    results = []

    for page in pages.values():
        info_list = page.get("imageinfo", [])

        if not info_list:
            continue

        info = info_list[0]
        meta = info.get("extmetadata", {})

        license_name = meta.get(
            "LicenseShortName", {}
        ).get("value", "")

        if not license_allowed(license_name):
            continue

        image_url = (
            info.get("thumburl")
            or info.get("url")
        )

        if not image_url:
            continue

        results.append({
            "url": image_url,
            "title": page.get("title", ""),
            "license": license_name,
            "license_url": meta.get(
                "LicenseUrl", {}
            ).get("value", ""),
            "artist": meta.get(
                "Artist", {}
            ).get("value", ""),
            "page_url": info.get(
                "descriptionurl", ""
            )
        })

    return results


def download_image(query, number):
    print("歴史画像を検索:", query)

    alternatives = [
        query,
        query + " historical photograph",
        query + " Wikimedia Commons",
        query + " public domain"
    ]

    candidates = []

    for search_query in alternatives:
        try:
            candidates = search_commons(search_query)

            if candidates:
                break

        except Exception as error:
            print("検索エラー:", error)

        time.sleep(1)

    if not candidates:
        raise RuntimeError(
            "利用条件を確認できる画像がありません: " + query
        )

    random.shuffle(candidates)

    # 画像ファイル自体も確認してから採用
    for selected in candidates[:15]:
        try:
            response = requests.get(
                selected["url"],
                headers=HEADERS,
                timeout=45
            )
            response.raise_for_status()

            image = Image.open(
                BytesIO(response.content)
            ).convert("RGB")

            if image.width < 400 or image.height < 300:
                continue

            path = WORK / f"image_{number}.jpg"
            image.save(path, quality=94)

            print("画像取得成功:", selected["title"])
            print("ライセンス:", selected["license"])

            return path, selected

        except Exception as error:
            print("画像読み込み失敗:", error)

    raise RuntimeError("画像をダウンロードできませんでした")


def fallback_image(number):
    image = Image.new(
        "RGB", (W, H), (20, 28, 45)
    )

    draw = ImageDraw.Draw(image)

    draw.text(
        (100, 800),
        "HISTORY",
        font=get_font(110),
        fill=(230, 230, 240)
    )

    path = WORK / f"fallback_{number}.jpg"
    image.save(path)

    return path


# ==========================================
# 4. VOICEVOX
# ==========================================

def make_voice(text, speaker, number, effect=""):
    speaker_id = SPEAKERS[speaker]

    response = requests.post(
        VOICEVOX + "/audio_query",
        params={
            "text": text,
            "speaker": speaker_id
        },
        timeout=90
    )
    response.raise_for_status()

    query = response.json()

    query["speedScale"] = 1.15
    query["volumeScale"] = 1.0
    query["intonationScale"] = 1.0

    response = requests.post(
        VOICEVOX + "/synthesis",
        params={"speaker": speaker_id},
        json=query,
        timeout=180
    )
    response.raise_for_status()

    raw = WORK / f"raw_{number}.wav"
    raw.write_bytes(response.content)

    output = WORK / f"voice_{number}.wav"

    if effect == "distortion":
        audio_filter = (
            "volume=1.8,"
            "asoftclip=type=tanh:threshold=0.8,"
            "volume=0.55,"
            "alimiter=limit=0.85"
        )
    else:
        audio_filter = "alimiter=limit=0.85"

    run([
        "ffmpeg", "-y",
        "-i", str(raw),
        "-af", audio_filter,
        str(output)
    ])

    return output


# ==========================================
# 5. オリジナル効果音
# ==========================================

def make_sound_effect(path, kind):
    rate = 44100
    seconds = 0.7 if kind == "whoosh" else 0.5

    total = int(rate * seconds)

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(rate)

        frames = bytearray()

        for i in range(total):
            t = i / rate
            progress = i / total

            if kind == "impact":
                envelope = math.exp(-10 * t)
                value = (
                    math.sin(2 * math.pi * 65 * t)
                    + 0.3 * math.sin(2 * math.pi * 120 * t)
                ) * envelope * 0.3
            else:
                envelope = math.sin(
                    math.pi * progress
                ) ** 1.5

                noise = random.uniform(-1, 1)

                tone = math.sin(
                    2 * math.pi * (150 + 900 * progress) * t
                )

                value = (
                    noise * 0.5 + tone * 0.3
                ) * envelope * 0.18

            value = max(-1, min(1, value))
            sample = int(value * 32767)

            frames.extend(struct.pack(
                "<hh", sample, sample
            ))

        wav.writeframes(frames)


def add_effect(voice, number, kind):
    effect = WORK / f"effect_{number}.wav"
    output = WORK / f"voice_effect_{number}.wav"

    make_sound_effect(effect, kind)

    run([
        "ffmpeg", "-y",
        "-i", str(voice),
        "-i", str(effect),
        "-filter_complex",
        (
            "[1:a]volume=0.30[fx];"
            "[0:a][fx]amix=inputs=2:"
            "duration=first:dropout_transition=0,"
            "alimiter=limit=0.85[a]"
        ),
        "-map", "[a]",
        str(output)
    ])

    return output


# ==========================================
# 6. 字幕の自動調整
# ==========================================

def wrap_text(draw, text, font, max_width):
    lines = []
    current = ""

    for char in text:
        test = current + char

        box = draw.textbbox(
            (0, 0),
            test,
            font=font,
            stroke_width=2
        )

        if box[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)

            current = char

    if current:
        lines.append(current)

    return lines


def make_subtitle(speaker, text, caption, number):
    canvas = Image.new(
        "RGBA", (W, H), (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(canvas)

    # 上部タイトル
    if caption:
        draw.rounded_rectangle(
            (45, 90, 1035, 260),
            radius=28,
            fill=(5, 12, 25, 215),
            outline=(255, 255, 255, 90),
            width=2
        )

        cap_font = get_font(42)

        cap_lines = wrap_text(
            draw, caption, cap_font, 880
        )

        y = 125

        for line in cap_lines[:2]:
            draw.text(
                (85, y),
                line,
                font=cap_font,
                fill=(255, 255, 255, 255)
            )
            y += 55

    # 字幕パネル
    draw.rounded_rectangle(
        (35, 1300, 1045, 1880),
        radius=35,
        fill=(7, 11, 24, 235),
        outline=(255, 255, 255, 100),
        width=3
    )

    if speaker == "犯人":
        name_color = (100, 220, 255, 255)
        portrait_path = ASSETS / "hannin.png"
    else:
        name_color = (255, 130, 220, 255)
        portrait_path = ASSETS / "purp.png"

    # キャラクター
    if portrait_path.exists():
        try:
            portrait = Image.open(
                portrait_path
            ).convert("RGBA")

            portrait.thumbnail((260, 410))

            canvas.alpha_composite(
                portrait,
                (50, 1410)
            )

        except Exception as error:
            print("キャラクター画像エラー:", error)

    draw = ImageDraw.Draw(canvas)

    # 話者名
    draw.text(
        (335, 1360),
        speaker,
        font=get_font(55),
        fill=name_color,
        stroke_width=2,
        stroke_fill=(0, 0, 0, 255)
    )

    # セリフを枠内に自動収容
    max_width = 665
    max_height = 430

    font_size = 58

    while font_size >= 24:
        text_font = get_font(font_size)

        lines = wrap_text(
            draw, text, text_font, max_width
        )

        line_height = font_size + 18

        if len(lines) * line_height <= max_height:
            break

        font_size -= 2

    y = 1460

    for line in lines:
        draw.text(
            (335, y),
            line,
            font=text_font,
            fill=(255, 255, 255, 255),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 255)
        )

        y += font_size + 18

    path = WORK / f"subtitle_{number}.png"
    canvas.save(path)

    return path


# ==========================================
# 7. 動画クリップ生成
# ==========================================

def make_clip(image_path, voice_path, subtitle_path, number):
    seconds = get_duration(voice_path) + 0.45

    output = WORK / f"clip_{number:04d}.mp4"

    run([
        "ffmpeg", "-y",
        "-loop", "1",
        "-i", str(image_path),
        "-i", str(voice_path),
        "-i", str(subtitle_path),
        "-filter_complex",
        (
            "[0:v]scale=1080:1920:"
            "force_original_aspect_ratio=increase,"
            "crop=1080:1920,"
            "zoompan="
            "z='min(zoom+0.0005,1.08)':"
            "d=1:s=1080x1920:fps=24[bg];"
            "[bg][2:v]overlay=0:0,format=yuv420p[v]"
        ),
        "-map", "[v]",
        "-map", "1:a",
        "-t", str(seconds),
        "-r", str(FPS),
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        str(output)
    ])

    return output


# ==========================================
# 8. 映画風BGM
# ==========================================

def make_bgm(seconds):
    rate = 44100
    path = WORK / "cinematic_bgm.wav"

    notes = [55.0, 82.41, 110.0, 164.81]

    total = int(rate * seconds)

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(rate)

        frames = bytearray()

        for i in range(total):
            t = i / rate

            fade_in = min(1.0, t / 3)
            fade_out = min(1.0, (seconds - t) / 3)
            fade = max(0, fade_in * fade_out)

            value = 0

            for index, note in enumerate(notes):
                value += math.sin(
                    2 * math.pi * note * t
                    + math.sin(t * 0.12) * 0.2
                ) * (0.018 / (index + 1))

            sample = int(
                max(-1, min(1, value * fade)) * 32767
            )

            frames.extend(struct.pack(
                "<hh", sample, sample
            ))

        wav.writeframes(frames)

    return path


# ==========================================
# 9. 台本から動画を生成
# ==========================================

def create_video(script):
    title = script["title"]
    credits = []
    clips = []

    line_number = 0

    print("動画生成開始:", title)

    for scene_number, scene in enumerate(script["scenes"]):

        try:
            image_path, info = download_image(
                scene["image_query"],
                scene_number
            )

            credits.append(info)

        except Exception as error:
            print("画像取得失敗:", error)

            image_path = fallback_image(
                scene_number
            )

        caption = scene.get("caption", "")

        for line_index, line in enumerate(scene["lines"]):
            speaker = line["speaker"]
            text = line["text"]
            effect = line.get("effect", "")

            if speaker not in SPEAKERS:
                raise ValueError(
                    "話者名が正しくありません: " + speaker
                )

            print(speaker + ": " + text)

            voice = make_voice(
                text,
                speaker,
                line_number,
                effect
            )

            if line_index == 0:
                voice = add_effect(
                    voice,
                    line_number,
                    "whoosh"
                )

            elif effect == "distortion":
                voice = add_effect(
                    voice,
                    line_number,
                    "impact"
                )

            subtitle = make_subtitle(
                speaker,
                text,
                caption,
                line_number
            )

            clip = make_clip(
                image_path,
                voice,
                subtitle,
                line_number
            )

            clips.append(clip)

            line_number += 1

    if not clips:
        raise RuntimeError("台本にセリフがありません")

    # 動画を連結
    concat_file = WORK / "concat.txt"

    with open(
        concat_file, "w", encoding="utf-8"
    ) as file:
        for clip in clips:
            file.write(
                "file '" + str(clip.resolve()) + "'\n"
            )

    joined = WORK / "joined.mp4"

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_file),
        "-c", "copy",
        str(joined)
    ])

    total_seconds = get_duration(joined)

    bgm = make_bgm(total_seconds)

    filename = safe_name(title)
    final = OUT / (filename + ".mp4")

    # BGMと音声をミックス
    run([
        "ffmpeg", "-y",
        "-i", str(joined),
        "-i", str(bgm),
        "-filter_complex",
        (
            "[1:a]volume=0.12[bgm];"
            "[0:a][bgm]amix=inputs=2:"
            "duration=first:dropout_transition=2,"
            "alimiter=limit=0.85[a]"
        ),
        "-map", "0:v",
        "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(final)
    ])

    # 出典ファイル
    source_path = OUT / (filename + "_sources.txt")

    with open(
        source_path, "w", encoding="utf-8"
    ) as file:
        file.write("タイトル: " + title + "\n\n")

        file.write("歴史情報の参考URL:\n")
        file.write(
            script.get("source", "未設定") + "\n\n"
        )

        file.write("画像の出典:\n\n")

        for info in credits:
            file.write("画像: " + info["title"] + "\n")
            file.write("作者: " + info["artist"] + "\n")
            file.write("ライセンス: " + info["license"] + "\n")
            file.write("ライセンスURL: " + info["license_url"] + "\n")
            file.write("画像ページ: " + info["page_url"] + "\n\n")

        file.write("音声クレジット:\n")
        file.write("VOICEVOX:剣崎雌雄\n")
        file.write("VOICEVOX:雨晴はう\n")

    print("動画完成:", final)


# ==========================================
# 10. メイン
# ==========================================

def main():
    print("History Shorts Bot 起動")

    # VOICEVOXの接続確認
    response = requests.get(
        VOICEVOX + "/version",
        timeout=15
    )
    response.raise_for_status()

    print("VOICEVOX接続成功:", response.text)

    script_path = ROOT / "script.json"

    if not script_path.exists():
        raise FileNotFoundError(
            "script.json がありません"
        )

    clean_work()

    with open(
        script_path, "r", encoding="utf-8"
    ) as file:
        script = json.load(file)

    if not script.get("scenes"):
        raise ValueError("シーンがありません")

    create_video(script)

    print("すべての動画生成が完了しました！")


if __name__ == "__main__":
    main()
