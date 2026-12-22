
import os
import json
import math
import wave
import struct
import random
import subprocess
import requests
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
OUTPUT = ROOT / "output"
TEMP = ROOT / "temp"

OUTPUT.mkdir(exist_ok=True)
TEMP.mkdir(exist_ok=True)

WIDTH, HEIGHT = 1080, 1920
FPS = 30
VOICEVOX = "http://127.0.0.1:50021"

SPEAKERS = {
    "犯人": 21,
    "パープ": 10
}

PURP_IMAGES = [
    "IMG_1741.png",
    "IMG_1745.png",
    "IMG_1746.png",
    "IMG_1747.png"
]

HANNIN_IMAGE = "IMG_1749.png"
WAIT_IMAGE = "IMG_1751.png"

FONT_PATHS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
]

def run(cmd):
    subprocess.run(cmd, check=True)

def get_font(size):
    for path in FONT_PATHS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def get_duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ])
    return float(result.decode().strip())

def voicevox_ready():
    for _ in range(60):
        try:
            r = requests.get(VOICEVOX + "/version", timeout=3)
            if r.ok:
                return True
        except requests.RequestException:
            pass
        import time
        time.sleep(2)
    raise RuntimeError("VOICEVOXが起動していません。daily.ymlを確認してください。")

def make_voice(text, speaker_name, output_path, effect=""):
    speaker_id = SPEAKERS[speaker_name]

    query = requests.post(
        VOICEVOX + "/audio_query",
        params={"text": text, "speaker": speaker_id},
        timeout=60
    )
    query.raise_for_status()
    data = query.json()

    data["speedScale"] = 1.12
    data["volumeScale"] = 1.0
    data["intonationScale"] = 1.08

    synthesis = requests.post(
        VOICEVOX + "/synthesis",
        params={"speaker": speaker_id},
        json=data,
        timeout=120
    )
    synthesis.raise_for_status()

    raw_path = Path(output_path).with_name(
        Path(output_path).stem + "_raw.wav"
    )
    raw_path.write_bytes(synthesis.content)

    if effect == "distortion":
        run([
            "ffmpeg", "-y", "-i", str(raw_path),
            "-af", "volume=1.12,asoftclip=type= tanh:threshold=0.75",
            "-ar", "48000", str(output_path)
        ])
        raw_path.unlink(missing_ok=True)
    else:
        raw_path.replace(output_path)

def search_commons(query, count=30):
    api = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": "filetype:bitmap " + query,
        "gsrnamespace": 6,
        "gsrlimit": count,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": 1400,
        "format": "json"
    }

    try:
        response = requests.get(
            api, params=params,
            headers={"User-Agent": "HistoryShortsBot/1.0"},
            timeout=30
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {})
    except Exception as e:
        print("画像検索エラー:", e)
        return []

    results = []

    for page in pages.values():
        info_list = page.get("imageinfo", [])
        if not info_list:
            continue

        info = info_list[0]
        meta = info.get("extmetadata", {})

        license_name = meta.get("LicenseShortName", {}).get("value", "")
        allowed = ["CC0", "Public domain", "CC BY", "CC BY-SA"]

        if not any(x.lower() in license_name.lower() for x in allowed):
            continue

        url = info.get("thumburl") or info.get("url")
        if url:
            results.append({
                "url": url,
                "title": page.get("title", ""),
                "license": license_name,
                "artist": meta.get("Artist", {}).get("value", "")
            })

    return results

def line_query(base_query, index, text):
    topics = [
        "British Empire historical map",
        "British Empire world map colonies",
        "British Empire decolonization independence",
        "British Empire historical colonies",
        "British Empire history",
        "British Empire historical illustration",
        "British Empire independence movement"
    ]

    if "British Empire" in base_query:
        return topics[index % len(topics)]

    return base_query

def download_image(info, index):
    path = TEMP / f"history_{index:03d}.jpg"

    try:
        response = requests.get(info["url"], timeout=40)
        response.raise_for_status()
        image = Image.open(BytesIO(response.content)).convert("RGB")
        image.save(path, quality=92)
        return path
    except Exception as e:
        print("画像ダウンロード失敗:", e)
        return None

def get_history_images(scene, total):
    base_query = scene.get("image_query", "historical documentary")
    images = []
    used = set()
    credits = []

    for i in range(total):
        query = line_query(
            base_query,
            i,
            scene["lines"][i]["text"]
        )

        results = search_commons(query, 30)
        selected = None

        for result in results:
            if result["title"] not in used:
                selected = result
                break

        if selected is None:
            # 検索結果が少ない場合は、元のテーマでもう一度探す
            results = search_commons(base_query, 40)
            for result in results:
                if result["title"] not in used:
                    selected = result
                    break

        if selected:
            used.add(selected["title"])
            path = download_image(selected, i)
            if path:
                images.append(path)
                credits.append(selected)
                print("画像取得:", selected["title"])
                continue

        images.append(None)
        print("画像取得失敗。背景画像を自動生成します。")

    return images, credits

def make_fallback_background(index):
    image = Image.new("RGB", (WIDTH, HEIGHT), (22, 29, 42))
    draw = ImageDraw.Draw(image)

    for y in range(HEIGHT):
        shade = int(20 + 25 * y / HEIGHT)
        draw.line((0, y, WIDTH, y), fill=(shade, shade + 3, shade + 12))

    draw.text(
        (70, 160),
        "HISTORY DOCUMENTARY",
        font=get_font(42),
        fill=(220, 220, 230)
    )
    return image

def make_background(path, index):
    if path and Path(path).exists():
        image = Image.open(path).convert("RGB")
    else:
        image = make_fallback_background(index)

    ratio = max(WIDTH / image.width, HEIGHT / image.height)
    size = (
        int(image.width * ratio),
        int(image.height * ratio)
    )
    image = image.resize(size, Image.Resampling.LANCZOS)

    left = (image.width - WIDTH) // 2
    top = (image.height - HEIGHT) // 2
    image = image.crop((left, top, left + WIDTH, top + HEIGHT))

    image = ImageEnhance.Brightness(image).enhance(0.58)
    image = ImageEnhance.Contrast(image).enhance(1.12)

    return image.convert("RGBA")

def wrap_text(draw, text, font, max_width):
    lines = []
    current = ""

    for char in text:
        test = current + char
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = char

    if current:
        lines.append(current)

    return lines

def load_character(filename, max_width=390, max_height=650):
    path = ASSETS / filename

    if not path.exists():
        print("キャラクター画像がありません:", path)
        return None

    image = Image.open(path).convert("RGBA")
    image.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
    return image

def add_character(canvas, speaker):
    if speaker == "犯人":
        filename = HANNIN_IMAGE
        x = WIDTH - 390
    else:
        filename = random.choice(PURP_IMAGES)
        x = 25

    character = load_character(filename)

    if character:
        y = HEIGHT - 1050
        canvas.alpha_composite(character, (x, y))

def add_wait_sign(canvas):
    sign = load_character(WAIT_IMAGE, 300, 220)

    if sign:
        canvas.alpha_composite(sign, (WIDTH - sign.width - 35, 60))

def create_frame(background_path, line, index):
    canvas = make_background(background_path, index)

    # 最初のセリフだけ待機中の札を表示
    if index == 0:
        add_wait_sign(canvas)

    add_character(canvas, line["speaker"])

    draw = ImageDraw.Draw(canvas)
    font = get_font(65)

    # 字幕の背景
    box_top = 1450
    box_bottom = 1785

    draw.rounded_rectangle(
        (35, box_top, WIDTH - 35, box_bottom),
        radius=32,
        fill=(5, 8, 15, 225),
        outline=(220, 220, 230, 170),
        width=3
    )

    speaker = line["speaker"]
    color = (150, 180, 255) if speaker == "パープ" else (255, 210, 130)

    draw.text(
        (75, box_top + 30),
        speaker,
        font=get_font(48),
        fill=color,
        stroke_width=2,
        stroke_fill=(0, 0, 0)
    )

    lines = wrap_text(draw, line["text"], font, 900)
    y = box_top + 105

    for txt in lines[:3]:
        draw.text(
            (75, y),
            txt,
            font=font,
            fill="white",
            stroke_width=4,
            stroke_fill=(0, 0, 0)
        )
        y += 85

    return canvas.convert("RGB")

def make_bgm(path, duration):
    sample_rate = 24000
    total = int(sample_rate * (duration + 1))

    # オリジナルの落ち着いたドキュメンタリー風コード進行
    chords = [
        [55.00, 82.41, 110.00, 164.81],
        [49.00, 73.42, 98.00, 146.83],
        [43.65, 65.41, 87.31, 130.81],
        [49.00, 73.42, 98.00, 146.83]
    ]

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        block = 4096

        for start in range(0, total, block):
            data = bytearray()

            for n in range(start, min(start + block, total)):
                t = n / sample_rate
                chord = chords[int(t / 5) % len(chords)]

                value = 0.0

                for j, freq in enumerate(chord):
                    value += math.sin(2 * math.pi * freq * t) * (
                        0.035 if j == 0 else 0.018
                    )

                # ゆっくりした低音の脈動
                value += 0.035 * math.sin(2 * math.pi * 41.2 * t)
                value *= 0.75 + 0.25 * math.sin(2 * math.pi * 0.12 * t)

                fade_in = min(1.0, t / 2.0)
                fade_out = min(1.0, max(0.0, (duration + 1 - t) / 2.0))
                value *= fade_in * fade_out

                sample = int(max(-1, min(1, value)) * 32767)
                data.extend(struct.pack("<hh", sample, sample))

            wav.writeframes(data)

def create_video(script):
    voicevox_ready()

    all_video_parts = []
    all_audio_parts = []
    image_credits = []
    part_number = 0

    for scene_number, scene in enumerate(script["scenes"]):
        lines = scene["lines"]
        history_images, credits = get_history_images(scene, len(lines))
        image_credits.extend(credits)

        for line_number, line in enumerate(lines):
            part_number += 1
            print("セリフ生成:", line["speaker"], line["text"])

            voice_path = TEMP / f"voice_{part_number:03d}.wav"
            frame_path = TEMP / f"frame_{part_number:03d}.jpg"
            video_path = TEMP / f"video_{part_number:03d}.mp4"

            make_voice(
                line["text"],
                line["speaker"],
                voice_path,
                line.get("effect", "")
            )

            frame = create_frame(
                history_images[line_number],
                line,
                part_number - 1
            )
            frame.save(frame_path, quality=94)

            duration = get_duration(voice_path) + 0.45

            run([
                "ffmpeg", "-y",
                "-loop", "1",
                "-framerate", str(FPS),
                "-i", str(frame_path),
                "-t", str(duration),
                "-vf", f"scale={WIDTH}:{HEIGHT},format=yuv420p",
                "-an",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-r", str(FPS),
                str(video_path)
            ])

            all_video_parts.append(video_path)
            all_audio_parts.append(voice_path)

    video_list = TEMP / "video_list.txt"
    with open(video_list, "w", encoding="utf-8") as f:
        for path in all_video_parts:
            f.write(f"file '{path.resolve()}'\n")

    audio_list = TEMP / "audio_list.txt"
    with open(audio_list, "w", encoding="utf-8") as f:
        for path in all_audio_parts:
            f.write(f"file '{path.resolve()}'\n")

    joined_video = TEMP / "joined_video.mp4"
    joined_voice = TEMP / "joined_voice.wav"
    bgm_path = TEMP / "documentary_bgm.wav"

    run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(video_list),
        "-c", "copy",
        str(joined_video)
    ])

    run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(audio_list),
        "-c:a", "pcm_s16le",
        str(joined_voice)
    ])

    duration = get_duration(joined_voice)
    make_bgm(bgm_path, duration)

    safe_title = "".join(
        c if c.isalnum() or c in " _-" else "_"
        for c in script.get("title", "history")
    ).strip()

    output_path = OUTPUT / f"{safe_title}.mp4"

    run([
        "ffmpeg", "-y",
        "-i", str(joined_video),
        "-i", str(joined_voice),
        "-i", str(bgm_path),
        "-filter_complex",
        "[1:a]volume=1.0[voice];"
        "[2:a]volume=0.22[bgm];"
        "[voice][bgm]amix=inputs=2:duration=first:dropout_transition=2,"
        "alimiter=limit=0.95[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        "-shortest",
        str(output_path)
    ])

    # 画像の出典・ライセンス情報を保存
    credit_path = OUTPUT / "image_credits.txt"
    with open(credit_path, "w", encoding="utf-8") as f:
        f.write("使用画像の出典情報\n\n")
        for item in image_credits:
            f.write(f"画像: {item['title']}\n")
            f.write(f"ライセンス: {item['license']}\n")
            f.write(f"作者: {item['artist']}\n\n")

    print("動画完成:", output_path)

def main():
    script_path = ROOT / "script.json"

    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)

    create_video(script)

if __name__ == "__main__":
    main()
