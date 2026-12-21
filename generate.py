
import json
import math
import random
import subprocess
import wave
import struct
import shutil
from pathlib import Path
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

# =====================================
# 基本設定
# =====================================

ROOT = Path(__file__).parent
OUT = ROOT / "output"
WORK = ROOT / "work"
ASSETS = ROOT / "assets"

for folder in (OUT, WORK, ASSETS):
    folder.mkdir(exist_ok=True)

W, H, FPS = 1080, 1920, 24
VOICEVOX = "http://127.0.0.1:50021"

SPEAKERS = {
    "犯人": 21,
    "パープ": 10
}

HEADERS = {
    "User-Agent": "HistoryShortsBot/1.0"
}

FONT_PATHS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
]

# =====================================
# FFmpeg
# =====================================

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


# =====================================
# 画像取得
# =====================================

def download_image(query, number):
    print("歴史画像を検索:", query)

    response = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": query + " filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": 30,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1400,
            "format": "json"
        },
        headers=HEADERS,
        timeout=40
    )
    response.raise_for_status()

    pages = response.json().get(
        "query", {}
    ).get("pages", {})

    candidates = []

    for page in pages.values():
        info = page.get("imageinfo", [{}])[0]
        meta = info.get("extmetadata", {})

        license_name = meta.get(
            "LicenseShortName", {}
        ).get("value", "")

        license_url = meta.get(
            "LicenseUrl", {}
        ).get("value", "")

        artist = meta.get(
            "Artist", {}
        ).get("value", "")

        if not license_name:
            continue

        license_lower = license_name.lower()

        # NC・NDなどの画像は除外
        if "nc" in license_lower or "nd" in license_lower:
            continue

        image_url = info.get("thumburl") or info.get("url")

        if image_url:
            candidates.append({
                "url": image_url,
                "title": page.get("title", ""),
                "license": license_name,
                "license_url": license_url,
                "artist": artist,
                "page_url": info.get("descriptionurl", "")
            })

    if not candidates:
        raise RuntimeError("使用条件を確認できる画像がありません")

    selected = random.choice(candidates)

    image_response = requests.get(
        selected["url"],
        headers=HEADERS,
        timeout=45
    )
    image_response.raise_for_status()

    image = Image.open(
        BytesIO(image_response.content)
    ).convert("RGB")

    path = WORK / f"image_{number}.jpg"
    image.save(path, quality=94)

    return path, selected


def fallback_image(number):
    image = Image.new(
        "RGB", (W, H), (18, 27, 43)
    )

    draw = ImageDraw.Draw(image)

    draw.text(
        (100, 800),
        "HISTORY",
        font=get_font(110),
        fill=(220, 220, 230)
    )

    path = WORK / f"image_{number}.jpg"
    image.save(path)

    return path


# =====================================
# VOICEVOX音声生成
# =====================================

def make_voice(text, speaker, number, effect=""):
    speaker_id = SPEAKERS[speaker]

    response = requests.post(
        f"{VOICEVOX}/audio_query",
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
        f"{VOICEVOX}/synthesis",
        params={"speaker": speaker_id},
        json=query,
        timeout=180
    )
    response.raise_for_status()

    raw = WORK / f"voice_raw_{number}.wav"
    raw.write_bytes(response.content)

    output = WORK / f"voice_{number}.wav"

    if effect == "distortion":
        audio_filter = (
            "volume=2,"
            "asoftclip=type=tanh:threshold=0.8,"
            "volume=0.55,"
            "alimiter=limit=0.90"
        )
    else:
        audio_filter = "alimiter=limit=0.90"

    run([
        "ffmpeg", "-y",
        "-i", str(raw),
        "-af", audio_filter,
        str(output)
    ])

    return output


# =====================================
# 効果音生成
# =====================================

def make_sound_effect(path, kind="whoosh"):
    sample_rate = 44100

    if kind == "impact":
        seconds = 0.55
    else:
        seconds = 0.75

    total = int(sample_rate * seconds)

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        frames = bytearray()

        for i in range(total):
            t = i / sample_rate
            progress = i / total

            if kind == "impact":
                envelope = math.exp(-9 * t)
                value = (
                    math.sin(2 * math.pi * 75 * t)
                    + 0.35 * math.sin(2 * math.pi * 130 * t)
                ) * envelope * 0.25

            else:
                envelope = math.sin(math.pi * progress) ** 1.5
                noise = random.uniform(-1, 1)
                tone = math.sin(
                    2 * math.pi * (180 + 800 * progress) * t
                )
                value = (noise * 0.55 + tone * 0.25) * envelope * 0.18

            sample = int(max(-1, min(1, value)) * 32767)
            frames.extend(struct.pack("<hh", sample, sample))

        wav.writeframes(frames)


def mix_voice_effect(voice_path, number, kind=None):
    if not kind:
        return voice_path

    effect_path = WORK / f"effect_{number}.wav"
    output_path = WORK / f"mixed_voice_{number}.wav"

    make_sound_effect(effect_path, kind)

    run([
        "ffmpeg", "-y",
        "-i", str(voice_path),
        "-i", str(effect_path),
        "-filter_complex",
        (
            "[1:a]volume=0.35[fx];"
            "[0:a][fx]amix=inputs=2:duration=first:"
            "dropout_transition=0,"
            "alimiter=limit=0.90[a]"
        ),
        "-map", "[a]",
        str(output_path)
    ])

    return output_path


# =====================================
# 字幕・キャラクター表示
# =====================================

def wrap_text(draw, text, text_font, max_width):
    lines = []
    current = ""

    for char in text:
        test = current + char

        width = draw.textbbox(
            (0, 0),
            test,
            font=text_font,
            stroke_width=2
        )[2]

        if width <= max_width:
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

    # 上部のシーンタイトル
    if caption:
        draw.rounded_rectangle(
            (55, 100, 1025, 250),
            radius=28,
            fill=(5, 12, 25, 205),
            outline=(255, 255, 255, 90),
            width=2
        )

        cap_font = get_font(43)
        cap_lines = wrap_text(
            draw, caption, cap_font, 880
        )

        y = 145

        for line in cap_lines[:2]:
            draw.text(
                (90, y),
                line,
                font=cap_font,
                fill=(255, 255, 255, 255)
            )
            y += 55

    # 会話字幕パネル
    draw.rounded_rectangle(
        (40, 1320, 1040, 1870),
        radius=35,
        fill=(7, 11, 24, 232),
        outline=(255, 255, 255, 100),
        width=3
    )

    if speaker == "犯人":
        name_color = (100, 220, 255, 255)
        portrait_path = ASSETS / "hannin.png"
    else:
        name_color = (255, 130, 220, 255)
        portrait_path = ASSETS / "purp.png"

    # キャラクター画像
    if portrait_path.exists():
        try:
            portrait = Image.open(
                portrait_path
            ).convert("RGBA")

            portrait.thumbnail((260, 400))

            canvas.alpha_composite(
                portrait,
                (55, 1410)
            )

        except Exception as error:
            print("キャラ画像エラー:", error)

    draw = ImageDraw.Draw(canvas)

    # 話者名
    draw.text(
        (335, 1380),
        speaker,
        font=get_font(55),
        fill=name_color,
        stroke_width=2,
        stroke_fill=(0, 0, 0, 255)
    )

    # セリフの横幅を計測して自動改行
    max_width = 650
    max_lines = 5
    font_size = 58

    while font_size >= 30:
        text_font = get_font(font_size)

        lines = wrap_text(
            draw, text, text_font, max_width
        )

        line_height = font_size + 18
        available_height = 400

        if (
            len(lines) <= max_lines
            and len(lines) * line_height <= available_height
        ):
            break

        font_size -= 2

    # 長文の場合も枠内に収める
    if font_size < 30:
        font_size = 30
        text_font = get_font(font_size)
        lines = wrap_text(
            draw, text, text_font, max_width
        )

    y = 1480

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


# =====================================
# 動画クリップ生成
# =====================================

def make_clip(image_path, voice_path, subtitle_path, number):
    seconds = get_duration(voice_path) + 0.35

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


# =====================================
# 映画風BGM
# =====================================

def make_bgm(seconds):
    sample_rate = 44100
    path = WORK / "bgm.wav"

    notes = [55.0, 110.0, 164.81, 220.0]

    total = int(sample_rate * seconds)

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        frames = bytearray()

        for i in range(total):
            t = i / sample_rate

            fade_in = min(1.0, t / 3)
            fade_out = min(1.0, (seconds - t) / 3)
            fade = max(0, fade_in * fade_out)

            value = 0.0

            for index, note in enumerate(notes):
                value += math.sin(
                    2 * math.pi * note * t
                    + math.sin(t * 0.12) * 0.3
                ) * (0.018 / (index + 1))

            sample = int(value * fade * 32767)

            frames.extend(
                struct.pack("<hh", sample, sample)
            )

        wav.writeframes(frames)

    return path


# =====================================
# 台本から動画を作成
# =====================================

def create_video(script):
    title = script["title"]

    clips = []
    credits = []
    line_number = 0

    print("動画生成開始:", title)

    for scene_number, scene in enumerate(script["scenes"]):

        try:
            image_path, info = download_image(
                scene["image_query"],
                scene_number
            )

            credits.append(
                "画像: " + info["title"] + "\n"
                + "作者: " + info["artist"] + "\n"
                + "ライセンス: " + info["license"] + "\n"
                + "ライセンスURL: " + info["license_url"] + "\n"
                + "画像ページ: " + info["page_url"]
            )

        except Exception as error:
            print("画像取得失敗:", error)
            image_path = fallback_image(scene_number)

        caption = scene.get("caption", "")

        for line_index, line in enumerate(scene["lines"]):
            speaker = line["speaker"]
            text = line["text"]
            effect = line.get("effect", "")

            if speaker not in SPEAKERS:
                raise ValueError(
                    "未登録の話者: " + speaker
                )

            print(speaker + ": " + text)

            voice = make_voice(
                text,
                speaker,
                line_number,
                effect
            )

            # シーン最初のセリフに場面転換音
            if line_index == 0:
                voice = mix_voice_effect(
                    voice,
                    line_number,
                    "whoosh"
                )

            # distortion指定時に効果音を追加
            elif effect == "distortion":
                voice = mix_voice_effect(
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

    # クリップを連結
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

    safe_title = "".join(
        c for c in title
        if c.isalnum() or c in " _-"
    ).strip() or "history"

    final = OUT / f"{safe_title}.mp4"

    # BGMを小さくミックス
    run([
        "ffmpeg", "-y",
        "-i", str(joined),
        "-i", str(bgm),
        "-filter_complex",
        (
            "[1:a]volume=0.12[bgm];"
            "[0:a][bgm]amix=inputs=2:"
            "duration=first:dropout_transition=2,"
            "alimiter=limit=0.90[a]"
        ),
        "-map", "0:v",
        "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(final)
    ])

    # 画像・歴史情報の出典
    source_file = OUT / f"{safe_title}_sources.txt"

    with open(
        source_file, "w", encoding="utf-8"
    ) as file:
        file.write("タイトル: " + title + "\n\n")

        file.write("歴史情報の参考URL:\n")
        file.write(
            script.get("source", "未設定") + "\n\n"
        )

        file.write("画像の出典:\n\n")

        for credit in credits:
            file.write(credit + "\n\n")

        file.write("音声クレジット:\n")
        file.write("VOICEVOX:剣崎雌雄\n")
        file.write("VOICEVOX:雨晴はう\n")

    print("動画完成:", final)


# =====================================
# メイン処理
# =====================================

def main():
    script_path = ROOT / "script.json"

    if not script_path.exists():
        raise FileNotFoundError(
            "script.json がありません"
        )

    # 前回の作業ファイルを整理
    for item in WORK.iterdir():
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            shutil.rmtree(item)

    with open(
        script_path, "r", encoding="utf-8"
    ) as file:
        script = json.load(file)

    if not script.get("scenes"):
        raise ValueError("シーンが設定されていません")

    create_video(script)

    print("すべての動画生成が完了しました！")


if __name__ == "__main__":
    main()
