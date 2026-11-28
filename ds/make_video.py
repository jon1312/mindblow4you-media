#!/usr/bin/env python3
"""Dropship Factory – build a 1080x1920 product short from supplier images.

Usage: python3 make_video.py spec.json out.mp4
spec = {
  "images": ["a.jpg", "b.jpg", ...],          # 3-6 real supplier images
  "captions": ["HOOK TEXT", "line 2", ...],   # one caption per image (first = hook)
  "cta": "Link in bio 👆",                     # last frame text (optional)
  "seconds_per_image": 2.6
}
"""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
if not os.path.exists(FONT):
    FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def wrap(draw, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def caption_png(text, path, size=78, y_frac=0.16):
    # the font has no emoji glyphs: keep on-video text plain (emojis go in the post caption)
    text = "".join(ch for ch in text if ord(ch) < 0x2000 or ch in "–—’“”€").strip()
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, size)
    lines = wrap(d, text, font, W - 160)
    lh = int(size * 1.22)
    y = int(H * y_frac)
    for ln in lines:
        tw = d.textlength(ln, font=font)
        x = (W - tw) / 2
        pad = 22
        d.rounded_rectangle([x - pad, y - 10, x + tw + pad, y + lh + 4], 18, fill=(0, 0, 0, 170))
        d.text((x, y), ln, font=font, fill=(255, 255, 255, 255))
        y += lh + 14
    img.save(path)


def frame_bg(src, path):
    im = Image.open(src).convert("RGB")
    bg = im.copy()
    s = max(W / bg.width, H / bg.height)
    bg = bg.resize((int(bg.width * s) + 2, int(bg.height * s) + 2)).filter(ImageFilter.GaussianBlur(40))
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.35)
    fg = im.copy()
    s = min((W - 60) / fg.width, (H * 0.62) / fg.height)
    fg = fg.resize((int(fg.width * s), int(fg.height * s)), Image.LANCZOS)
    bg.paste(fg, ((W - fg.width) // 2, int(H * 0.36)))
    bg.save(path, quality=92)


def main(spec_path, out):
    spec = json.load(open(spec_path))
    imgs, caps = spec["images"], spec["captions"]
    dur = float(spec.get("seconds_per_image", 2.6))
    tmp = tempfile.mkdtemp()
    parts = []
    for i, src in enumerate(imgs):
        bgp, capp, part = f"{tmp}/bg{i}.jpg", f"{tmp}/cap{i}.png", f"{tmp}/p{i}.mp4"
        frame_bg(src, bgp)
        caption_png(caps[i] if i < len(caps) else "", capp, size=86 if i == 0 else 72)
        n = int(dur * FPS)
        zoom = f"zoompan=z='min(zoom+0.0009,1.08)':d={n}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS}"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", bgp, "-i", capp,
                        "-filter_complex", f"[0:v]scale=1188:2112,{zoom}[v];[v][1:v]overlay=0:0,format=yuv420p",
                        "-t", str(dur), "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", part], check=True)
        parts.append(part)
    if spec.get("cta"):
        capp, part = f"{tmp}/cta.png", f"{tmp}/cta.mp4"
        caption_png(spec["cta"], capp, size=84, y_frac=0.45)
        bgp = f"{tmp}/bg0.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", bgp, "-i", capp,
                        "-filter_complex", "[0:v]boxblur=20[b];[b][1:v]overlay=0:0,format=yuv420p",
                        "-t", "1.8", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", part], check=True)
        parts.append(part)
    lst = f"{tmp}/list.txt"
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    total = dur * len(imgs) + (1.8 if spec.get("cta") else 0)
    # silent stereo track (platforms prefer an audio stream; TikTok can add music via autoAddMusic)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-f", "lavfi", "-t", str(total), "-i", "anullsrc=r=44100:cl=stereo",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-maxrate", "3500k", "-bufsize", "7000k",
                    "-c:a", "aac", "-b:a", "96k", "-shortest", "-movflags", "+faststart", out], check=True)
    print(out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
