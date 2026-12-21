
import os
import sys
import json
import math
import random
import subprocess
import requests
import textwrap
from pathlib import Path
from datetime import date
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from gtts import gTTS

# =====================================
# 基本設定
# =====================================

WIDTH = 1080
HEIGHT = 1920
FPS = 24

ROOT = Path(__file__).parent
OUT = ROOT / "output"
WORK = ROOT / "work"

OUT.mkdir(exist_ok=True)
WORK.mkdir(exist_ok=True)

HEADERS = {
    "User-Agent": "HistoryShortsBot/1.0 (educational video project)"
}

# =====================================
# 歴史データ
# =====================================

TOPICS = [
    {
        "title": "ローマ帝国はなぜ衰退した？",
        "script": [
            {
                "text": "かつて地中海世界を支配したローマ帝国。その領土は非常に広大でした。",
                "query": "Roman Empire ancient Rome",
                "caption": "地中海世界を支配した巨大帝国"
            },
            {
                "text": "しかし、広大な領土を管理することは簡単ではありませんでした。",
                "query": "Roman Empire map ancient",
                "caption": "広すぎる領土の管理"
            },
            {
                "text": "政治的な混乱や経済問題、軍事的な負担など、さまざまな問題が重なりました。",
                "query": "ancient Roman ruins",
                "caption": "政治・経済・軍事の問題"
            },
            {
                "text": "西ローマ帝国は476年に滅亡しました。ただし東ローマ帝国はその後も長く存続しました。",
                "query": "Byzantine Constantinople ancient",
                "caption": "476年、西ローマ帝国が滅亡"
            }
        ],
        "source": "https://www.britannica.com/place/Roman-Empire"
    },
    {
        "title": "ピラミッドはどう建設された？",
        "script": [
            {
                "text": "古代エジプトには、現在も残る巨大なピラミッドがあります。",
                "query": "Great Pyramid Giza Egypt",
                "caption": "古代エジプトの巨大建造物"
            },
            {
                "text": "建設には大量の石材と、多くの労働者が必要でした。",
                "query": "Egypt pyramid limestone blocks",
                "caption": "大量の石材と労働力"
            },
            {
                "text": "労働者の生活を支える集落や食料の記録も発見されています。",
                "query": "Giza workers village archaeology",
                "caption": "労働者の暮らしも明らかに"
            },
            {
                "text": "具体的な建設方法には未解明の部分もあります。ピラミッドは今も研究が続く歴史の謎です。",
                "query": "Great Pyramid interior Egypt",
                "caption": "今も研究が続く建設の謎"
            }
        ],
        "source": "https://www.britannica.com/topic/Pyramids-of-Giza"
    },
    {
        "title": "明治維新で日本はどう変わった？",
        "script": [
            {
                "text": "19世紀の日本は、江戸幕府によって統治されていました。",
                "query": "Edo period Japan old painting",
                "caption": "江戸幕府の時代"
            },
            {
                "text": "しかし、国内外の情勢が変化し、幕府の政治体制は大きく揺らぎます。",
                "query": "Black ships Perry Japan",
                "caption": "大きく変化する国内外の情勢"
            },
            {
                "text": "1868年、明治政府が成立し、政治や社会の仕組みが大きく変わりました。",
                "query": "Meiji Restoration Japan historical",
                "caption": "1868年、明治維新"
            },
            {
                "text": "日本は近代国家を目指し、教育や産業、軍事などの制度を急速に改革していきました。",
                "query": "Meiji era Japan modernization",
                "caption": "近代化へ進む日本"
            }
        ],
        "source": "https://www.britannica.com/event/Meiji-Restoration"
    },
    {
        "title": "ポンペイを襲った大噴火",
        "script": [
            {
                "text": "古代ローマ時代、イタリアにはポンペイという都市がありました。",
                "query": "Pompeii ancient city ruins",
                "caption": "古代ローマの都市ポンペイ"
            },
            {
                "text": "79年、ヴェスヴィオ火山が大規模な噴火を起こしました。",
                "query": "Mount Vesuvius volcano",
                "caption": "79年、ヴェスヴィオ火山が噴火"
            },
            {
                "text": "火山灰などによって都市は埋まり、その後長い間地中に残されました。",
                "query": "Pompeii archaeological excavation",
                "caption": "火山噴出物に覆われた都市"
            },
            {
                "text": "発掘によって当時の建物や暮らしが明らかになり、古代ローマを知る貴重な資料となっています。",
                "query": "Pompeii ancient Roman street",
                "caption": "古代の暮らしを伝える遺跡"
            }
        ],
        "source": "https://www.britannica.com/place/Pompeii"
    },
    {
        "title": "シルクロードの本当の役割",
        "script": [
            {
                "text": "シルクロードは、東アジアと西アジアなどを結んだ交易路の総称です。",
                "query": "Silk Road ancient map",
                "caption": "東西を結んだ交易路"
            },
            {
                "text": "絹だけでなく、香辛料や工芸品なども各地へ運ばれました。",
                "query": "Silk Road ancient caravan",
                "caption": "絹や香辛料が行き交う"
            },
            {
                "text": "商品だけではなく、宗教や技術、文化も広がっていきました。",
                "query": "Dunhuang Mogao caves",
                "caption": "宗教や文化も伝わった"
            },
            {
                "text": "シルクロードは、異なる文明が交流する重要な役割を果たしたのです。",
                "query": "Silk Road Samarkand architecture",
                "caption": "文明をつないだ道"
            }
        ],
        "source": "https://www.britannica.com/topic/Silk-Road-trade-route"
    },
    {
        "title": "モンゴル帝国の驚くべき拡大",
        "script": [
            {
                "text": "13世紀、チンギス・ハンはモンゴルの諸部族を統合しました。",
                "query": "Genghis Khan historical painting",
                "caption": "チンギス・ハンの登場"
            },
            {
                "text": "その後、モンゴル帝国はユーラシア各地へ勢力を広げました。",
                "query": "Mongol Empire historical map",
                "caption": "広大な地域へ拡大"
            },
            {
                "text": "帝国内では交易や人々の移動も活発になりました。",
                "query": "Mongol Empire Silk Road caravan",
                "caption": "交易と人々の移動"
            },
            {
                "text": "やがて帝国は複数の政権へ分かれましたが、その歴史的影響は広範囲に及びました。",
                "query": "Mongol Empire historical illustration",
                "caption": "世界史に大きな影響を残した"
            }
        ],
        "source": "https://www.britannica.com/place/Mongol-empire"
    },
    {
        "title": "黒死病がヨーロッパを変えた",
        "script": [
            {
                "text": "14世紀、ヨーロッパではペストが大流行しました。",
                "query": "Black Death medieval illustration",
                "caption": "14世紀のペスト流行"
            },
            {
                "text": "交易や人の移動などを通じて、感染は各地へ広がりました。",
                "query": "Medieval European trading port",
                "caption": "人や物の移動と感染拡大"
            },
            {
                "text": "人口の大幅な減少は、労働や経済、社会の仕組みにも影響しました。",
                "query": "Medieval Europe town illustration",
                "caption": "社会と経済への大きな影響"
            },
            {
                "text": "ペストの流行は、ヨーロッパの歴史を大きく変えた出来事の一つです。",
                "query": "Medieval Europe historical painting",
                "caption": "歴史を変えた感染症"
            }
        ],
        "source": "https://www.britannica.com/event/Black-Death"
    },
    {
        "title": "産業革命は何を変えた？",
        "script": [
            {
                "text": "18世紀後半、イギリスで産業革命が始まりました。",
                "query": "Industrial Revolution England factory",
                "caption": "イギリスから始まった産業革命"
            },
            {
                "text": "機械の導入によって、工場で大量に製品を生産できるようになりました。",
                "query": "Industrial Revolution textile mill",
                "caption": "機械による大量生産"
            },
            {
                "text": "鉄道や蒸気機関などの発展も、人々の移動や物流を変えました。",
                "query": "Early steam locomotive",
                "caption": "蒸気機関と鉄道の発展"
            },
            {
                "text": "産業革命は経済や都市、働き方を大きく変え、現代社会の基礎にもつながりました。",
                "query": "Industrial Revolution historical city",
                "caption": "現代社会につながる大変革"
            }
        ],
        "source": "https://www.britannica.com/event/Industrial-Revolution"
    }
]

# =====================================
# 日本語フォント
# =====================================

def get_font(size):
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    ]

    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


# =====================================
# Wikimedia Commons画像取得
# =====================================

def get_image(query):
    api = "https://commons.wikimedia.org/w/api.php"

    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 6,
        "gsrlimit": 8,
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
            timeout=25
        )
        response.raise_for_status()

        pages = response.json().get(
            "query", {}
        ).get("pages", {})

        for page in pages.values():
            info = page.get("imageinfo", [{}])[0]
            url = info.get("thumburl") or info.get("url")

            if not url:
                continue

            image_response = requests.get(
                url,
                headers=HEADERS,
                timeout=30
            )
            image_response.raise_for_status()

            img = Image.open(
                BytesIO(image_response.content)
            ).convert("RGB")

            if img.width < 300 or img.height < 200:
                continue

            metadata = info.get("extmetadata", {})

            artist = metadata.get(
                "Artist", {}
            ).get("value", "Unknown")

            license_name = metadata.get(
                "LicenseShortName", {}
            ).get("value", "Unknown")

            file_title = page.get("title", "")

            artist = str(artist)
            license_name = str(license_name)

            return (
                img,
                file_title,
                artist[:100],
                license_name[:50]
            )

    except Exception as e:
        print("画像取得エラー:", e)

    return None


# =====================================
# 代替画像
# =====================================

def create_fallback(query):
    img = Image.new(
        "RGB",
        (WIDTH, HEIGHT),
        (25, 30, 45)
    )

    draw = ImageDraw.Draw(img)

    draw.rectangle(
        (0, 0, WIDTH, HEIGHT),
        fill=(20, 28, 45)
    )

    title_font = get_font(58)
    small_font = get_font(32)

    draw.text(
        (80, 650),
        "HISTORY",
        font=title_font,
        fill=(230, 190, 100)
    )

    draw.text(
        (80, 800),
        query,
        font=small_font,
        fill="white"
    )

    draw.text(
        (80, 1700),
        "HISTORY SHORTS",
        font=small_font,
        fill=(180, 180, 180)
    )

    return img


# =====================================
# 画像デザイン
# =====================================

def make_scene_image(scene, title, index, folder):
    result = get_image(scene["query"])

    if result:
        img, file_title, artist, license_name = result
        credit = f"Image: {artist} / {license_name}"
        source_url = (
            "https://commons.wikimedia.org/wiki/"
            + requests.utils.quote(file_title.replace(" ", "_"))
        )
    else:
        img = create_fallback(scene["query"])
        credit = "Illustration placeholder"
        source_url = "Image unavailable"

    img = img.resize(
        (WIDTH, HEIGHT),
        Image.Resampling.LANCZOS
    ).convert("RGBA")

    # 画面全体を暗くする
    overlay = Image.new(
        "RGBA",
        (WIDTH, HEIGHT),
        (0, 0, 0, 75)
    )

    img = Image.alpha_composite(img, overlay)

    draw = ImageDraw.Draw(img)

    # 上部タイトル
    title_font = get_font(48)
    caption_font = get_font(68)
    small_font = get_font(23)

    draw.rounded_rectangle(
        (55, 75, 1025, 210),
        radius=28,
        fill=(10, 10, 15, 205)
    )

    draw.text(
        (85, 110),
        "HISTORY SHORTS",
        font=title_font,
        fill=(255, 205, 100)
    )

    # 下部字幕背景
    draw.rounded_rectangle(
        (45, 1320, 1035, 1690),
        radius=35,
        fill=(0, 0, 0, 205)
    )

    caption = scene["caption"]

    lines = textwrap.wrap(
        caption,
        width=16
    )

    y = 1400

    for line in lines:
        draw.text(
            (85, y),
            line,
            font=caption_font,
            fill="white",
            stroke_width=3,
            stroke_fill="black"
        )
        y += 100

    # シーン番号
    draw.text(
        (85, 1780),
        f"{index + 1}/4",
        font=small_font,
        fill=(255, 220, 130)
    )

    # 画像クレジット
    draw.text(
        (85, 1830),
        credit[:90],
        font=get_font(17),
        fill=(230, 230, 230)
    )

    path = folder / f"scene_{index}.jpg"

    img.convert("RGB").save(
        path,
        quality=90
    )

    return path, source_url


# =====================================
# 音声生成
# =====================================

def make_audio(topic, folder):
    narration = "。".join(
        scene["text"].rstrip("。")
        for scene in topic["script"]
    ) + "。"

    audio_path = folder / "narration.mp3"

    tts = gTTS(
        text=narration,
        lang="ja",
        slow=False
    )

    tts.save(str(audio_path))

    return audio_path, narration


# =====================================
# 動画時間取得
# =====================================

def get_duration(audio_path):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path)
        ],
        capture_output=True,
        text=True,
        check=True
    )

    return float(result.stdout.strip())


# =====================================
# 動画生成
# =====================================

def render_video(images, audio, output):
    duration = get_duration(audio)
    scene_duration = duration / len(images)

    command = ["ffmpeg", "-y"]

    for image_path in images:
        command.extend([
            "-loop", "1",
            "-framerate", str(FPS),
            "-t", str(scene_duration + 0.15),
            "-i", str(image_path)
        ])

    audio_index = len(images)

    command.extend(["-i", str(audio)])

    filters = []

    for i in range(len(images)):
        filters.append(
            f"[{i}:v]"
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},"
            f"fps={FPS},"
            f"setsar=1,"
            f"format=yuv420p,"
            f"trim=duration={scene_duration:.4f},"
            f"setpts=PTS-STARTPTS"
            f"[v{i}]"
        )

    inputs = "".join(
        f"[v{i}]" for i in range(len(images))
    )

    filters.append(
        inputs +
        f"concat=n={len(images)}:v=1:a=0[v]"
    )

    command.extend([
        "-filter_complex", ";".join(filters),
        "-map", "[v]",
        "-map", f"{audio_index}:a:0",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        "-movflags", "+faststart",
        str(output)
    ])

    subprocess.run(
        command,
        check=True
    )


# =====================================
# メイン処理
# =====================================

def main():
    print("歴史ショート生成開始")

    # 日付ごとに2本を決定
    rng = random.Random(date.today().isoformat())
    selected = rng.sample(TOPICS, 2)

    sources = []

    for number, topic in enumerate(selected, start=1):
        print("\n動画作成:", topic["title"])

        folder = WORK / f"video_{number}"
        folder.mkdir(exist_ok=True)

        images = []

        for i, scene in enumerate(topic["script"]):
            print("画像取得:", i + 1)

            image_path, source_url = make_scene_image(
                scene,
                topic["title"],
                i,
                folder
            )

            images.append(image_path)
            sources.append(
                f"{topic['title']} | {source_url}"
            )

        print("ナレーション生成中")

        audio, narration = make_audio(
            topic,
            folder
        )

        output = OUT / f"history_{number}.mp4"

        print("動画をレンダリング中")

        render_video(
            images,
            audio,
            output
        )

        if not output.exists() or output.stat().st_size < 10000:
            raise RuntimeError("動画ファイルの生成に失敗しました")

        print("完成:", output)

        sources.append(
            f"歴史情報参考: {topic['source']}"
        )

        sources.append(
            f"ナレーション: {narration}"
        )

    with open(
        OUT / "sources.txt",
        "w",
        encoding="utf-8"
    ) as f:
        f.write("\n".join(sources))

    print("\nすべての動画生成が完了しました！")


if __name__ == "__main__":
    main()
