"""Build the V2 ParkLens presentation video (<10 min) from anonymized 18-slide PNGs and TTS narration."""
from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "final/video"
SLIDE_DIR = ROOT / "final/presentation/rendered"
NARRATION_PATH = ROOT / "final/presentation/narration.json"
MAX_SECONDS = 595.0  # Strictly below the 10-minute (600s) course limit
CLASS_META_PATH = ROOT / "final/presentation/現場報告/class_meta.json"


def _load_forbidden_names() -> list[str]:
    if CLASS_META_PATH.exists():
        return list(json.loads(CLASS_META_PATH.read_text(encoding="utf-8")).get("forbidden_names", []))
    return [x.strip() for x in os.getenv("PARKLENS_FORBIDDEN_NAMES", "").split(",") if x.strip()]


def run(args: list[str]) -> None:
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


def duration(path: Path) -> float:
    with wave.open(str(path)) as f:
        return f.getnframes() / f.getframerate()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def subtitles(text: str, offset: float, seconds: float) -> list[tuple[float, float, str]]:
    chunks = re.findall(r"[^，。；！？：]+[，。；！？：]?", text)
    chunks = [x[i : i + 34] for x in chunks for i in range(0, len(x), 34)]
    total = sum(len(x) for x in chunks) or 1
    elapsed = 0.0
    result = []
    for chunk in chunks:
        end = elapsed + seconds * len(chunk) / total
        result.append((offset + elapsed, offset + end, chunk))
        elapsed = end
    return result


def verify_no_names(label: str, text: str) -> None:
    forbidden = _load_forbidden_names()
    if not forbidden:
        return
    hits = [name for name in forbidden if name in text]
    if hits:
        raise RuntimeError(f"Privacy check failed on {label}: {hits}")


async def _edge_tts_to_mp3(text: str, mp3_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(mp3_path))


def _sapi_to_wav(text: str, wav_path: Path) -> None:
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.SelectVoice('Microsoft Hanhan Desktop'); "
        "$s.Rate = 1; "
        f"$s.SetOutputToWaveFile('{wav_path}'); "
        f"$s.Speak([IO.File]::ReadAllText('{wav_path.with_suffix('.txt')}', [Text.Encoding]::UTF8)); "
        "$s.Dispose()"
    )
    txt_file = wav_path.with_suffix(".txt")
    txt_file.write_text(text, encoding="utf-8")
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    finally:
        if txt_file.exists():
            txt_file.unlink()


def synthesize_audio(segments: list[dict], voice: str, rate: str) -> str:
    audio_dir = OUT / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    for old in audio_dir.glob("slide-*.*"):
        old.unlink()

    use_edge = True
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        use_edge = False

    engine_label = f"edge-tts ({voice}, rate={rate})"
    if use_edge:
        try:
            for seg in segments:
                idx = seg["slide"]
                mp3 = audio_dir / f"slide-{idx:02d}.mp3"
                wav = audio_dir / f"slide-{idx:02d}.wav"
                asyncio.run(_edge_tts_to_mp3(seg["narration"], mp3, voice, rate))
                run([
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(mp3), "-ar", "44100", "-ac", "2", str(wav),
                ])
                mp3.unlink(missing_ok=True)
                print(f"TTS slide {idx:02d}: {duration(wav):.2f}s", flush=True)
            return engine_label
        except Exception as exc:
            print(f"edge-tts failed ({exc}); falling back to Windows SAPI...", flush=True)
            for old in audio_dir.glob("slide-*.*"):
                old.unlink()

    engine_label = "Windows System.Speech (Microsoft Hanhan Desktop, Rate=1)"
    for seg in segments:
        idx = seg["slide"]
        raw_wav = audio_dir / f"slide-{idx:02d}.raw.wav"
        wav = audio_dir / f"slide-{idx:02d}.wav"
        _sapi_to_wav(seg["narration"], raw_wav)
        run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(raw_wav), "-ar", "44100", "-ac", "2", str(wav),
        ])
        raw_wav.unlink(missing_ok=True)
        print(f"SAPI slide {idx:02d}: {duration(wav):.2f}s", flush=True)
    return engine_label


def encode_slide(segment: dict) -> tuple[Path, float, float]:
    index = segment["slide"]
    frame = SLIDE_DIR / f"slide-{index:02d}.png"
    audio = OUT / f"audio/slide-{index:02d}.wav"
    target = OUT / f"parts/slide-{index:02d}.mp4"
    if not frame.exists():
        raise FileNotFoundError(f"Missing rendered slide PNG: {frame}")
    if not audio.exists():
        raise FileNotFoundError(f"Missing synthesized WAV: {audio}")
    spoken = duration(audio)
    seconds = math.ceil((spoken + 0.5) * 10) / 10
    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-framerate", "10", "-i", str(frame), "-i", str(audio),
        "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-preset", "fast",
        "-tune", "stillimage", "-crf", "20", "-pix_fmt", "yuv420p",
        "-r", "10", "-threads", "2", "-c:a", "aac", "-b:a", "128k",
        "-ar", "44100", "-ac", "2", "-af", "apad", "-t", str(seconds), str(target),
    ])
    print(f"Encoded slide {index:02d}: {seconds:.1f}s (spoken {spoken:.2f}s)", flush=True)
    return target, seconds, spoken


def write_script_md(segments: list[dict], engine_label: str) -> None:
    lines = [
        "# ParkLens V2 逐頁口播稿（18 頁匿名公開版）",
        "",
        f"- 對應簡報：`final/presentation/deliverables/智慧停車AI_Agent_期末報告.pptx`（18 頁）",
        f"- 語音引擎：`{engine_label}`",
        "- 目標片長：< 10 分鐘（符合課程規範）",
        "",
    ]
    total_chars = 0
    for seg in segments:
        text = seg["narration"]
        total_chars += len(text)
        lines.append(f"## 第 {seg['slide']:02d} 頁：{seg['title']}")
        lines.append(text)
        lines.append("")
    lines.insert(4, f"- 總字數：{total_chars:,} 字")
    md_path = ROOT / "final/presentation/逐頁口播稿.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild-audio", action="store_true", help="Re-synthesize narration audio.")
    parser.add_argument("--voice", default="zh-TW-HsiaoChenNeural")
    parser.add_argument("--rate", default="+6%")
    args = parser.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    parts_dir = OUT / "parts"
    parts_dir.mkdir(exist_ok=True)
    for old in parts_dir.glob("slide-*.mp4"):
        old.unlink()

    narration_raw = NARRATION_PATH.read_text(encoding="utf-8")
    verify_no_names("narration.json", narration_raw)
    narration = json.loads(narration_raw)["segments"]
    if len(narration) != 18:
        raise RuntimeError(f"Expected 18 narration segments, got {len(narration)}")

    if args.rebuild_audio or not all((OUT / f"audio/slide-{s['slide']:02d}.wav").exists() for s in narration):
        engine_label = synthesize_audio(narration, args.voice, args.rate)
    else:
        engine_label = f"Reused audio ({args.voice}, rate={args.rate})"

    write_script_md(narration, engine_label)

    with ThreadPoolExecutor(max_workers=2) as pool:
        encoded = list(pool.map(encode_slide, narration))

    cues: list[tuple[float, float, str]] = []
    chapters: list[dict] = []
    offset = 0.0
    for segment, (_, seconds, spoken) in zip(narration, encoded):
        chapters.append({"start_seconds": round(offset, 3), "title": segment["title"], "slide": segment["slide"]})
        cues.extend(subtitles(segment["narration"], offset, spoken))
        offset += seconds

    if offset >= MAX_SECONDS:
        raise RuntimeError(f"Video duration {offset:.2f}s exceeds safe limit {MAX_SECONDS:.1f}s (<10 min)!")

    srt_body = "\n\n".join(
        f"{i}\n{stamp(start)} --> {stamp(end)}\n{text}"
        for i, (start, end, text) in enumerate(cues, 1)
    ) + "\n"
    verify_no_names("ParkLens_Final_Presentation.srt", srt_body)
    srt = OUT / "ParkLens_Final_Presentation.srt"
    srt.write_text(srt_body, encoding="utf-8")

    listing = parts_dir / "concat.txt"
    listing.write_text("\n".join(f"file '{path.as_posix()}'" for path, _, _ in encoded) + "\n", encoding="utf-8")

    output = OUT / "ParkLens_Final_Presentation.mp4"
    run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(srt),
        "-map", "0:v", "-map", "0:a", "-map", "1:0",
        "-c:v", "copy", "-c:a", "copy", "-c:s", "mov_text",
        "-metadata:s:s:0", "language=zho",
        "-metadata", "title=ParkLens 智慧停車 AI Agent 期末報告（V2）",
        "-movflags", "+faststart", str(output),
    ])

    mp4_sha = sha256_file(output)
    manifest = {
        "version": "v2-a2z-18slides-20261220",
        "voice": engine_label,
        "subtitle_timing": "Sentence timing proportional to narration length within each measured audio segment; not word alignment.",
        "subtitle_cues": len(cues),
        "slides": len(narration),
        "has_actual_demo": False,
        "duration_seconds": round(offset, 3),
        "duration_mmss": f"{int(offset)//60:02d}:{int(offset)%60:02d}",
        "bytes": output.stat().st_size,
        "sha256": mp4_sha,
        "chapters": chapters,
    }
    (OUT / "video_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    chapter_text = "\n".join(f"{int(x['start_seconds'])//60:02d}:{int(x['start_seconds'])%60:02d} {x['title']}" for x in chapters)
    yt_desc = (
        "標題：ParkLens 智慧停車 AI Agent｜第 7 組期末專題（V2・18 頁精簡版）\n\n"
        "說明：\n"
        "本影片依 2020 A–Z SOP 架構呈現 ParkLens V2 智慧停車 AI Agent（一鍵找附近車位、單題極簡追問、遇滿保留條件改選、本機無個資隱性回饋與 PDCA 巡檢閉環），"
        "以及臺中 122.7 萬筆校準模型（+30m Top-1 有位率 96.28%、ECE 0.0045）與新北 6,155 萬筆歷史基準比較（Purged 重訓一致）。\n"
        "POC 誠實邊界：資料統計截止 2026-12-05（Asia/Taipei），系統與文件修訂日期 2026-12-20；連續觀測未滿 8 週且缺來源官方更新時間，明確維持 production_go = false；隱性回饋已完成功能與模擬驗證，真實駕駛線上 A/B 列為 Future Work。\n"
        "GitHub：https://github.com/cotaj6011-coder/AIot_MidtermReport\n"
        "公開快照展示站：https://parklens-final-demo.onrender.com/\n\n"
        f"影片長度：{manifest['duration_mmss']}（符合期末 < 10 分鐘規範）\n"
        f"語音引擎：{engine_label}\n\n"
        "章節：\n"
        f"{chapter_text}\n\n"
        "上傳後請確認觀看權限為「不公開」或「公開」、開啟繁體中文字幕，並將新版網址更新至 final/SUBMISSION_TEXT.txt 與 iLearning。\n"
    )
    verify_no_names("YouTube上傳說明.txt", yt_desc)
    (OUT / "YouTube上傳說明.txt").write_text(yt_desc, encoding="utf-8")

    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
