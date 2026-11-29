import asyncio, os, re, subprocess, tempfile
from flask import Flask, send_file, jsonify
import edge_tts
import imageio_ffmpeg

app = Flask(__name__)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
VOICE = "ar-EG-SalmaNeural"
HERE = os.path.dirname(os.path.abspath(__file__))

TEXTS = [
    "في سماء بعيدة، كانت نجمة صغيرة اسمها نور، ضوءها أضعف من كل النجوم.",
    "حزنت نور لأن الكل كان يضحك على ضوءها الخافت.",
    "وفي ليلة مظلمة، ضاع طفل صغير في الغابة، ومعه شمعة انطفأت.",
    "نزلت نور بهدوء، ولمعت فوق الطفل بكل ما فيها من نور.",
    "مشى الطفل وراء ضوئها، حتى وصل إلى بيته سالمًا.",
    "وعرفت نور أن ضوءها الصغير كان كافيًا، وأن لكل نجمة وقتها.",
]


def find_images():
    exts = (".jpg", ".jpeg", ".png")
    names = sorted(f for f in os.listdir(HERE) if f.lower().endswith(exts))
    return [os.path.join(HERE, n) for n in names]


def make_voice(text, path):
    asyncio.run(edge_tts.Communicate(text, VOICE).save(path))


def duration(path):
    out = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def make_clip(img, audio, out):
    d = duration(audio) + 0.4
    frames = int(d * 24)
    vf = (
        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
        f"zoompan=z='min(zoom+0.0008,1.2)':d={frames}:"
        "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps=24,format=yuv420p"
    )
    subprocess.run(
        [FFMPEG, "-y", "-i", img, "-i", audio, "-vf", vf, "-af", "apad",
         "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac",
         "-ar", "44100", "-ac", "2", "-t", str(d), out],
        check=True, capture_output=True)


def build_video(images, texts, out_path, tts=make_voice):
    if len(images) != len(texts):
        raise ValueError(f"عدد الصور {len(images)} ومش بيساوي عدد المشاهد {len(texts)}")
    with tempfile.TemporaryDirectory() as tmp:
        clips = []
        for i, (img, text) in enumerate(zip(images, texts), 1):
            audio = os.path.join(tmp, f"a{i}.mp3")
            clip = os.path.join(tmp, f"c{i}.mp4")
            tts(text, audio)
            make_clip(img, audio, clip)
            clips.append(clip)
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")
        subprocess.run(
            [FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lst,
             "-c", "copy", out_path], check=True, capture_output=True)


@app.route("/")
def home():
    return "شغال ✅ افتح /make عشان يعمل الفيديو"


@app.route("/make")
def make():
    out = "/tmp/story.mp4"
    try:
        build_video(find_images(), TEXTS, out)
    except Exception as e:
        return jsonify({"error": str(e)[:500]}), 500
    return send_file(out, mimetype="video/mp4", as_attachment=True,
                     download_name="story.mp4")
