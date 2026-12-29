"""Dựng video dọc 1080x1920 từ ảnh, giọng đọc và phụ đề bằng FFmpeg."""
import shutil
import subprocess
import textwrap
import wave
from pathlib import Path

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Arial,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,1,2,70,70,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def wav_seconds(path):
    with wave.open(str(path), "rb") as f:
        return f.getnframes() / f.getframerate()


def _stamp(seconds):
    cs = int(round(seconds * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def subtitles(narrations, durations):
    """Mỗi cảnh chia thành các dòng ngắn, thời lượng theo số ký tự."""
    lines, start = [], 0.0
    for text, length in zip(narrations, durations):
        chunks = textwrap.wrap(" ".join(text.split()).replace("{", "(").replace("}", ")"), 56) or [""]
        total = sum(len(c) for c in chunks) or 1
        t = start
        for chunk in chunks:
            end = t + length * len(chunk) / total
            lines.append(f"Dialogue: 0,{_stamp(t)},{_stamp(end)},Sub,,0,0,0,,{chunk}")
            t = end
        start += length
    return ASS_HEADER + "\n".join(lines) + "\n"


def _ffmpeg(args, cwd):
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("Không tìm thấy FFmpeg")
    res = subprocess.run([exe, "-y", "-loglevel", "error", *args], cwd=cwd, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=900,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if res.returncode:
        raise RuntimeError("FFmpeg lỗi: " + res.stderr[-500:])


def render(folder, images, audios, narrations):
    """Mọi file đầu vào nằm trong folder. Trả về đường dẫn video.mp4."""
    folder = Path(folder)
    durations = [wav_seconds(a) for a in audios]
    clips = []
    for i, (image, audio, length) in enumerate(zip(images, audios, durations)):
        clip = f"clip{i}.mp4"
        _ffmpeg(["-loop", "1", "-framerate", "30", "-i", Path(image).name, "-i", Path(audio).name,
                 "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p",
                 "-t", f"{length:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-r", "30",
                 "-c:a", "aac", "-ar", "48000", "-ac", "2", clip], folder)
        clips.append(clip)
    (folder / "list.txt").write_text("".join(f"file '{c}'\n" for c in clips), encoding="utf-8")
    (folder / "sub.ass").write_text(subtitles(narrations, durations), encoding="utf-8-sig")
    _ffmpeg(["-f", "concat", "-safe", "0", "-i", "list.txt", "-vf", "ass=sub.ass", "-c:v", "libx264",
             "-preset", "veryfast", "-c:a", "copy", "-movflags", "+faststart", "video.mp4"], folder)
    for name in clips:
        (folder / name).unlink(missing_ok=True)
    return folder / "video.mp4"
