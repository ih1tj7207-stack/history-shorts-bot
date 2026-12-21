
import math
import wave
import struct
import random
import subprocess
import requests
import datetime

from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageOps
from gtts import gTTS

ROOT = Path(__file__).parent
OUT = ROOT / "output"
WORK = ROOT / "work"

OUT.mkdir(exist_ok=True)
WORK.mkdir(exist_ok=True)

W, H, FPS = 1080, 1920, 24

HEADERS = {
    "User-Agent": "HistoryShortsBot/3.0"
}

VOICE_SPEED = 1.30
BGM_VOLUME = 0.12
SFX_VOLUME = 0.32

TOPICS = [
    {
        "title": "ローマ帝国はなぜ衰退した？",
        "source": "https://www.britannica.com/place/Roman-Empire",
        "scenes": [
            ("かつて地中海世界を支配したローマ帝国。その領土は広大でした。",
             "Roman Empire ancient Rome",
             "地中海世界を支配した巨大帝国"),
            ("しかし、広大な領土を管理することは簡単ではありませんでした。",
             "Roman Empire ancient map",
             "広すぎる領土の管理"),
            ("政治の混乱、経済問題、軍事的な負担など、複数の問題が重なりました。",
             "Ancient Roman ruins",
             "政治・経済・軍事の問題"),
            ("西ローマ帝国は476年に滅亡しました。一方、東ローマ帝国はその後も長く存続しました。",
             "Byzantine Constantinople",
             "476年、西ローマ帝国が滅亡")
        ]
    },
    {
        "title": "ピラミッドはどう建設された？",
        "source": "https://www.britannica.com/topic/Pyramids-of-Giza",
        "scenes": [
            ("古代エジプトには、現在も残る巨大なピラミッドがあります。",
             "Great Pyramid Giza Egypt",
             "古代エジプトの巨大建造物"),
            ("建設には大量の石材と、多くの労働者が必要でした。",
             "Egypt pyramid limestone blocks",
             "大量の石材と労働力"),
            ("労働者の生活を支える集落や食料の記録も発見されています。",
             "Giza workers village archaeology",
             "労働者の暮らしも明らかに"),
            ("具体的な建設方法には未解明の部分もあります。研究は現在も続いています。",
             "Great Pyramid interior Egypt",
             "今も研究が続く建設の謎")
        ]
    },
    {
        "title": "明治維新で日本はどう変わった？",
        "source": "https://www.britannica.com/event/Meiji-Restoration",
        "scenes": [
            ("19世紀の日本は、江戸幕府によって統治されていました。",
             "Edo period Japan old painting",
             "江戸幕府の時代"),
            ("しかし、国内外の情勢が変化し、幕府の政治体制は揺らぎます。",
             "Black ships Perry Japan",
             "大きく変化する国内外の情勢"),
            ("1868年、明治政府が成立し、政治や社会の仕組みが変わりました。",
             "Meiji Restoration Japan historical",
             "1868年、明治維新"),
            ("日本は教育や産業などの制度を改革し、近代化を進めていきました。",
             "Meiji era Japan modernization",
             "近代化へ進む日本")
        ]
    },
    {
        "title": "ポンペイを襲った大噴火",
        "source": "https://www.britannica.com/place/Pompeii",
        "scenes": [
            ("古代ローマ時代、イタリアにはポンペイという都市がありました。",
             "Pompeii ancient city ruins",
             "古代ローマの都市ポンペイ"),
            ("西暦79年、ヴェスヴィオ火山が大規模な噴火を起こしました。",
             "Mount Vesuvius volcano",
             "西暦79年、火山が噴火"),
            ("火山灰などによって都市は埋まり、その後長い間地中に残されました。",
             "Pompeii archaeological excavation",
             "火山噴出物に覆われた都市"),
            ("発掘によって当時の建物や暮らしが明らかになっています。",
             "Pompeii ancient Roman street",
             "古代の暮らしを伝える遺跡")
        ]
    },
    {
        "title": "シルクロードの本当の役割",
        "source": "https://www.britannica.com/topic/Silk-Road-trade-route",
        "scenes": [
            ("シルクロードは、東アジアと西アジアなどを結んだ交易路の総称です。",
             "Silk Road ancient map",
             "東西を結んだ交易路"),
            ("絹だけでなく、香辛料や工芸品なども各地へ運ばれました。",
             "Silk Road ancient caravan",
             "絹や香辛料が行き交う"),
            ("商品だけではなく、宗教や技術、文化も広がっていきました。",
             "Dunhuang Mogao caves",
             "宗教や文化も伝わった"),
            ("異なる文明が交流する重要な役割を果たしたのです。",
             "Silk Road Samarkand architecture",
             "文明をつないだ道")
        ]
    },
    {
        "title": "産業革命は何を変えた？",
        "source": "https://www.britannica.com/event/Industrial-Revolution",
        "scenes": [
            ("18世紀後半、イギリスで産業革命が始まりました。",
             "Industrial Revolution England factory",
             "イギリスから始まった産業革命"),
            ("機械の導入によって、工場で大量に製品を生産できるようになりました。",
             "Industrial Revolution textile mill",
             "機械による大量生産"),
            ("鉄道や蒸気機関の発展も、人々の移動や物流を変えました。",
             "Early steam locomotive",
             "蒸気機関と鉄道の発展"),
            ("産業革命は経済や都市、働き方を大きく変えました。",
             "Industrial Revolution historical city",
             "現代社会につながる大変革")
        ]
    }
]


def run(cmd):
    subprocess.run(cmd, check=True)


def font(size):
    paths = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"
    ]

    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


def get_image(query):
    api = "https://commons.wikimedia.org/w/api.php"

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 6,
        "gsrlimit": 10,
        "prop": "imageinfo",
        "iiprop": "url|extmetadata",
        "iiurlwidth": 1200,
        "format": "json"
    }

    try:
        response = requests.get(
            api, params=params,
            headers=HEADERS, timeout=30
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

            if not license_name:
                continue

            license_lower = license_name.lower()

            if "nc" in license_lower or "nd" in license_lower:
                continue

            url = info.get("thumburl") or info.get("url")

            if not url:
                continue

            image_response = requests.get(
                url, headers=HEADERS, timeout=30
            )
            image_response.raise_for_status()

            img = Image.open(
                BytesIO(image_response.content)
            ).convert("RGB")

            if img.width < 300 or img.height < 200:
                continue

            artist = metadata.get(
                "Artist", {}
            ).get("value", "Unknown")

            return (
                img,
                page.get("title", ""),
                artist,
                license_name
            )

    except Exception as error:
        print("画像取得エラー:", error)

    return None


def fallback_image(query):
    img = Image.new("RGB", (W, H), (25, 32, 48))
    draw = ImageDraw.Draw(img)

    draw.text(
        (70, 750), "HISTORY",
        font=font(85),
        fill=(220, 180, 100)
    )

    draw.text(
        (70, 900), query,
        font=font(38),
        fill="white"
    )

    return img


def make_scene_image(scene, index, folder):
    text, query, caption = scene
    result = get_image(query)

    if result:
        img, title, artist, license_name = result

        credit = (
            f"Title: {title}\n"
            f"Artist: {artist}\n"
            f"License: {license_name}\n\n"
        )
    else:
        img = fallback_image(query)
        credit = "Fallback illustration\n\n"

    img = ImageOps.fit(
        img, (W, H),
        method=Image.Resampling.LANCZOS
    ).convert("RGBA")

    overlay = Image.new(
        "RGBA", (W, H), (5, 8, 18, 85)
    )

    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle(
        (45, 65, 1035, 220),
        radius=25,
        fill=(8, 12, 22, 215)
    )

    draw.text(
        (80, 105),
        "HISTORY DOCUMENTARY",
        font=font(37),
        fill=(232, 190, 110)
    )

    draw.rounded_rectangle(
        (45, 1370, 1035, 1710),
        radius=28,
        fill=(5, 8, 15, 220)
    )

    f = font(62)
    lines = []
    current = ""

    for char in caption:
        test = current + char

        if draw.textbbox((0, 0), test, font=f)[2] < 890:
            current = test
        else:
            lines.append(current)
            current = char

    if current:
        lines.append(current)

    y = 1440

    for line in lines:
        draw.text(
            (85, y), line,
            font=f,
            fill="white",
            stroke_width=3,
            stroke_fill="black"
        )
        y += 95

    draw.text(
        (80, 1800),
        f"SCENE {index + 1:02}",
        font=font(28),
        fill=(225, 195, 135)
    )

    path = folder / f"scene_{index}.jpg"

    img.convert("RGB").save(
        path, quality=94
    )

    with open(
        folder / "image_credits.txt",
        "a", encoding="utf-8"
    ) as file:
        file.write(credit)

    return path


# =====================================
# ナレーション
# =====================================

def make_voice(text, index, folder):
    raw = folder / f"voice_raw_{index}.mp3"
    fast = folder / f"voice_{index}.mp3"

    gTTS(
        text=text,
        lang="ja",
        slow=False
    ).save(str(raw))

    run([
        "ffmpeg", "-y",
        "-i", str(raw),
        "-filter:a", f"atempo={VOICE_SPEED}",
        "-c:a", "libmp3lame",
        "-b:a", "128k",
        str(fast)
    ])

    return fast


def audio_duration(path):
    result = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path)
    ], text=True)

    return float(result.strip())


# =====================================
# 映画風のオリジナルBGM
# =====================================

def make_bgm(duration, path, seed):
    print("映画風BGMを作曲中...")

    random.seed(seed)

    sample_rate = 24000
    total = int(duration * sample_rate)

    chords = [
        [110.00, 130.81, 164.81],
        [98.00, 116.54, 146.83],
        [82.41, 98.00, 123.47],
        [92.50, 110.00, 138.59]
    ]

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        chunk = 4096

        for start in range(0, total, chunk):
            frames = []

            for n in range(start, min(start + chunk, total)):
                t = n / sample_rate
                chord = chords[int(t / 9) % len(chords)]

                fade_in = min(1.0, t / 3)
                fade_out = min(1.0, (duration - t) / 4)
                envelope = max(0, min(fade_in, fade_out))

                pad = 0.0

                for j, freq in enumerate(chord):
                    pad += (
                        math.sin(2 * math.pi * freq * t)
                        * (0.035 / (j + 1))
                    )

                bass = (
                    math.sin(2 * math.pi * 55 * t)
                    * 0.025
                    * (0.5 + 0.5 * math.sin(2 * math.pi * 0.5 * t))
                )

                shimmer = (
                    math.sin(2 * math.pi * 440 * t)
                    * 0.006
                )

                sample = (pad + bass + shimmer) * envelope
                sample = max(-0.8, min(0.8, sample))

                value = int(sample * 32767)

                frames.append(
                    struct.pack("<hh", value, value)
                )

            wav.writeframes(b"".join(frames))


# =====================================
# 短いシネマティック効果音
# =====================================

def make_transition_sound(path, seed):
    random.seed(seed)

    sample_rate = 24000
    duration = 0.55

    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)

        frames = []

        for n in range(int(sample_rate * duration)):
            t = n / sample_rate

            progress = t / duration
            envelope = max(0, 1 - progress) ** 1.6

            # 低い衝撃音
            boom = math.sin(
                2 * math.pi * (85 - 35 * progress) * t
            ) * 0.22

            # 短い風切り音
            noise = random.uniform(-1, 1)
            whoosh = noise * (progress ** 2) * 0.12

            sample = (boom + whoosh) * envelope
            sample = max(-0.8, min(0.8, sample))

            value = int(sample * 32767)

            frames.append(
                struct.pack("<hh", value, value)
            )

        wav.writeframes(b"".join(frames))


# =====================================
# ナレーションと効果音を合成
# =====================================

def make_clip(image, voice, sfx, output):
    duration = audio_duration(voice)

    run([
        "ffmpeg", "-y",
        "-loop", "1",
        "-framerate", str(FPS),
        "-i", str(image),
        "-i", str(voice),
        "-i", str(sfx),

        "-filter_complex",
        (
            "[1:a]volume=1.0[voice];"
            f"[2:a]volume={SFX_VOLUME},adelay=100|100[fx];"
            "[voice][fx]amix=inputs=2:duration=first:"
            "dropout_transition=0[a]"
        ),

        "-map", "0:v",
        "-map", "[a]",

        "-vf",
        "scale=1180:2100:force_original_aspect_ratio=increase,"
        "crop=1180:2100,"
        "zoompan=z='min(zoom+0.00035,1.07)':"
        "x='iw/2-(iw/zoom/2)':"
        "y='ih/2-(ih/zoom/2)':"
        "d=1:s=1080x1920:fps=24,"
        "setsar=1",

        "-t", str(duration),
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "160k",
        "-shortest",
        str(output)
    ])


# =====================================
# 動画を結合してBGMを追加
# =====================================

def final_mix(clips, bgm, output):
    concat_file = WORK / "concat.txt"

    concat_file.write_text(
        "".join(
            f"file '{clip.resolve()}'\n"
            for clip in clips
        ),
        encoding="utf-8"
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

    run([
        "ffmpeg", "-y",
        "-i", str(joined),
        "-i", str(bgm),

        "-filter_complex",
        (
            f"[1:a]volume={BGM_VOLUME}[bg];"
            "[0:a][bg]amix=inputs=2:duration=first:"
            "dropout_transition=3,"
            "alimiter=limit=0.95[a]"
        ),

        "-map", "0:v",
        "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(output)
    ])


# =====================================
# 動画1本を生成
# =====================================

def create_video(topic, number):
    folder = WORK / f"video_{number}"
    folder.mkdir(exist_ok=True)

    clips = []

    sfx = folder / "transition.wav"
    make_transition_sound(sfx, number)

    voice_files = []

    for i, scene in enumerate(topic["scenes"]):
        print("シーン生成:", i + 1)

        image = make_scene_image(
            scene, i, folder
        )

        voice = make_voice(
            scene[0], i, folder
        )

        voice_files.append(voice)

        clip = folder / f"clip_{i}.mp4"

        make_clip(
            image,
            voice,
            sfx,
            clip
        )

        clips.append(clip)

    total_duration = sum(
        audio_duration(v) for v in voice_files
    )

    bgm = folder / "cinematic_bgm.wav"

    make_bgm(
        total_duration + 3,
        bgm,
        number
    )

    output = OUT / f"history_{number}.mp4"

    final_mix(
        clips,
        bgm,
        output
    )

    credits = folder / "image_credits.txt"

    source_file = OUT / f"history_{number}_source.txt"

    source_file.write_text(
        "Topic: " + topic["title"] + "\n"
        "Historical reference: " + topic["source"] + "\n"
        "Music: Original computer-generated composition\n"
        "Sound effects: Original computer-generated sound\n"
        "Image credits:\n"
        + credits.read_text(encoding="utf-8"),
        encoding="utf-8"
    )

    print("完成:", output)


# =====================================
# メイン
# =====================================

def main():
    print("HISTORY DOCUMENTARY BOT START")

    today = datetime.date.today().isoformat()
    rng = random.Random(today)

    selected = rng.sample(TOPICS, 2)

    for number, topic in enumerate(selected, 1):
        print("\n動画:", topic["title"])
        create_video(topic, number)

    print("\n全動画の生成が完了しました！")


if __name__ == "__main__":
    main()
