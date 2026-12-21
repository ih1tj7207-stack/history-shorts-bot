
import json
import math
import random
import subprocess
import wave
import struct
import textwrap
from pathlib import Path
from io import BytesIO

import requests
from PIL import Image, ImageDraw, ImageFont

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

FONT_PATHS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
]


def run(command):
    subprocess.run(command, check=True)


def font(size):
    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])
    return float(result.decode().strip())


def download_image(query, number):
    print("画像検索:", query)

    response = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": query + " filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": 20,
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": 1400,
            "format": "json"
        },
        headers={"User-Agent": "HistoryShortsBot/1.0"},
        timeout=30
    )
    response.raise_for_status()

    pages = response.json().get("query", {}).get("pages", {})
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

        # ライセンスを確認できない画像は使わない
        if not license_name:
            continue

        low = license_name.lower()

        if "nc" in low or "nd" in low:
            continue

        image_url = info.get("thumburl") or info.get("url")

        if image_url:
            candidates.append({
                "url": image_url,
                "title": page.get("title", ""),
                "license": license_name,
                "license_url": license_url,
                "page_url": info.get("descriptionurl", "")
            })

    if not candidates:
        raise RuntimeError("利用条件を確認できる画像がありません")

    selected = random.choice(candidates)

    image_response = requests.get(
        selected["url"], timeout=40
    )
    image_response.raise_for_status()

    image = Image.open(
        BytesIO(image_response.content)
    ).convert("RGB")

    path = WORK / f"image_{number}.jpg"
    image.save(path, quality=92)

    return path, selected


def fallback_image(number):
    image = Image.new("RGB", (W, H), (20, 28, 45))
    draw = ImageDraw.Draw(image)

    draw.text(
        (100, 800),
        "HISTORY",
        font=font(110),
        fill="white"
    )

    path = WORK / f"image_{number}.jpg"
    image.save(path)

    return path


def make_voice(text, speaker, number, effect=""):
    speaker_id = SPEAKERS[speaker]

    response = requests.post(
        f"{VOICEVOX}/audio_query",
        params={
            "text": text,
            "speaker": speaker_id
        },
        timeout=60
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
        timeout=120
    )
    response.raise_for_status()

    raw = WORK / f"raw_{number}.wav"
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


def make_subtitle(speaker, text, number):
    canvas = Image.new(
        "RGBA", (W, H), (0, 0, 0, 0)
    )

    draw = ImageDraw.Draw(canvas)

    draw.rounded_rectangle(
        (45, 1370, 1035, 1850),
        radius=35,
        fill=(8, 12, 25, 225),
        outline=(255, 255, 255, 100),
        width=3
    )

    if speaker == "犯人":
        name_color = (100, 220, 255, 255)
        portrait = ASSETS / "hannin.png"
    else:
        name_color = (255, 130, 220, 255)
        portrait = ASSETS / "purp.png"

    if portrait.exists():
        try:
            character = Image.open(
                portrait
            ).convert("RGBA")

            character.thumbnail((240, 300))
            canvas.alpha_composite(
                character, (65, 1500)
            )
        except Exception as error:
            print("キャラ画像エラー:", error)

    draw = ImageDraw.Draw(canvas)

    draw.text(
        (340, 1435),
        speaker,
        font=font(54),
        fill=name_color,
        stroke_width=2,
        stroke_fill=(0, 0, 0, 255)
    )

    lines = textwrap.wrap(text, width=17)
    y = 1530

    for line in lines[:4]:
        draw.text(
            (340, y),
            line,
            font=font(58),
            fill=(255, 255, 255, 255),
            stroke_width=3,
            stroke_fill=(0, 0, 0, 255)
        )
        y += 85

    path = WORK / f"subtitle_{number}.png"
    canvas.save(path)

    return path


def make_clip(image_path, voice_path, subtitle_path, number):
    seconds = duration(voice_path) + 0.25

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
            "zoompan=z='min(zoom+0.0005,1.08)':"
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


def make_bgm(seconds):
    sample_rate = 44100
    path = WORK / "bgm.wav"

    notes = [110.0, 164.81, 220.0, 261.63]
    total = int(sample_rate * seconds)

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        frames = bytearray()

        for i in range(total):
            t = i / sample_rate

            fade = min(1.0, t / 2)
            fade *= min(1.0, (seconds - t) / 2)

            value = 0.0

            for index, note in enumerate(notes):
                value += math.sin(
                    2 * math.pi * note * t
                    + math.sin(t * 0.15) * 0.4
                ) * (0.018 / (index + 1))

            sample = int(value * fade * 32767)
            frames.extend(
                struct.pack("<hh", sample, sample)
            )

        wav.writeframes(frames)

    return path


def create_video(script):
    title = script["title"]
    clips = []
    credits = []
    line_number = 0

    print("動画生成開始:", title)

    for scene_number, scene in enumerate(script["scenes"]):
        try:
            image_path, info = download_image(
                scene["image_query"], scene_number
            )

            credits.append(
                f'{info["title"]}\n'
                f'License: {info["license"]}\n'
                f'License URL: {info["license_url"]}\n'
                f'Image page: {info["page_url"]}'
            )

        except Exception as error:
            print("画像取得失敗:", error)
            image_path = fallback_image(scene_number)

        for line in scene["lines"]:
            speaker = line["speaker"]
            text = line["text"]
            effect = line.get("effect", "")

            if speaker not in SPEAKERS:
                raise ValueError(
                    f"話者が登録されていません: {speaker}"
                )

            print(f"{speaker}: {text}")

            voice = make_voice(
                text, speaker, line_number, effect
            )

            subtitle = make_subtitle(
                speaker, text, line_number
            )

            clip = make_clip(
                image_path, voice, subtitle, line_number
            )

            clips.append(clip)
            line_number += 1

    if not clips:
        raise RuntimeError("台本にセリフがありません")

    concat_file = WORK / "concat.txt"

    with open(concat_file, "w", encoding="utf-8") as file:
        for clip in clips:
            file.write(
                f"file '{clip.resolve()}'\n"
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

    total_seconds = duration(joined)
    bgm = make_bgm(total_seconds)

    safe_title = "".join(
        c for c in title
        if c.isalnum() or c in " _-"
    ).strip() or "history"

    final = OUT / f"{safe_title}.mp4"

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

    source_file = OUT / f"{safe_title}_sources.txt"

    with open(source_file, "w", encoding="utf-8") as file:
        file.write(f"Title: {title}\n\n")
        file.write("Historical source:\n")
        file.write(script.get("source", "未設定"))
        file.write("\n\nImage credits:\n")

        for credit in credits:
            file.write(credit + "\n\n")

        file.write("Voice credits:\n")
        file.write("VOICEVOX:剣崎雌雄\n")
        file.write("VOICEVOX:雨晴はう\n")

    print("動画完成:", final)


def main():
    script_path = ROOT / "script.json"

    if not script_path.exists():
        raise FileNotFoundError(
            "script.json が見つかりません"
        )

    with open(script_path, "r", encoding="utf-8") as file:
        script = json.load(file)

    create_video(script)

    print("全工程完了！")


if __name__ == "__main__":
    main()
