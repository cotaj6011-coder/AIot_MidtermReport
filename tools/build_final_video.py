"""Assemble the reviewed slide images and locally synthesized narration."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import re
import subprocess
import wave

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'final/video'


def run(args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)


def duration(path):
    with wave.open(str(path)) as f:
        return f.getnframes() / f.getframerate()


def stamp(seconds):
    ms = round(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'


def subtitles(text, offset, seconds):
    chunks = re.findall(r'[^，。；！？]+[，。；！？]?', text)
    chunks = [x[i:i+38] for x in chunks for i in range(0, len(x), 38)]
    total = sum(len(x) for x in chunks)
    elapsed = 0
    result = []
    for chunk in chunks:
        end = elapsed + seconds * len(chunk) / total
        result.append((offset + elapsed, offset + end, chunk))
        elapsed = end
    return result


def encode_slide(segment):
    index = segment['slide']
    frame = ROOT / f'final/presentation/rendered/slide-{index:02}.png'
    audio = OUT / f'audio/slide-{index:02}.wav'
    target = OUT / f'parts/slide-{index:02}.mp4'
    seconds = math.ceil((duration(audio) + .4) * 10) / 10
    if not target.exists() or target.stat().st_mtime < max(frame.stat().st_mtime, audio.stat().st_mtime):
        run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
             '-loop', '1', '-framerate', '10', '-i', str(frame), '-i', str(audio),
             '-vf', 'scale=1280:720', '-c:v', 'libx264', '-preset', 'fast',
             '-tune', 'stillimage', '-crf', '21', '-pix_fmt', 'yuv420p',
             '-r', '10', '-threads', '2', '-c:a', 'aac', '-b:a', '128k',
             '-ar', '44100', '-ac', '2', '-af', 'apad', '-t', str(seconds), str(target)])
    print(f'Encoded slide {index:02}: {seconds:.1f}s', flush=True)
    return target, seconds, duration(audio)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--include-demo', action='store_true')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'parts').mkdir(exist_ok=True)
    narration = json.loads((ROOT / 'final/presentation/narration.json').read_text(encoding='utf-8'))['segments']
    with ThreadPoolExecutor(max_workers=2) as pool:
        encoded = list(pool.map(encode_slide, narration))
    cues, chapters, offset = [], [], 0.0
    for segment, (path, seconds, spoken) in zip(narration, encoded):
        chapters.append({'start_seconds':round(offset,3), 'title':segment['title'], 'slide':segment['slide']})
        cues.extend(subtitles(segment['narration'], offset, spoken))
        offset += seconds
    if args.include_demo:
        demo = json.loads((OUT / 'demo/manifest.json').read_text(encoding='utf-8'))
        chapters.append({'start_seconds':round(offset,3), 'title':'實際操作 Demo（固定快照重播）'})
        for scene in demo['scenes']:
            path = OUT / 'demo' / scene['encoded_file']
            encoded.append((path, scene['duration'], scene['duration']))
            cues.extend(subtitles(scene['narration'], offset, scene['spoken_duration']))
            offset += scene['duration']
    srt = OUT / 'ParkLens_Final_Presentation.srt'
    srt.write_text('\n\n'.join(f'{i}\n{stamp(start)} --> {stamp(end)}\n{text}' for i,(start,end,text) in enumerate(cues,1))+'\n', encoding='utf-8')
    listing = OUT / 'parts/concat.txt'
    listing.write_text('\n'.join("file '"+path.as_posix()+"'" for path,_,_ in encoded)+'\n', encoding='utf-8')
    output = OUT / 'ParkLens_Final_Presentation.mp4'
    run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0',
         '-i', str(listing), '-i', str(srt), '-map', '0:v', '-map', '0:a', '-map', '1:0',
         '-c:v', 'copy', '-c:a', 'copy', '-c:s', 'mov_text', '-metadata:s:s:0', 'language=zho',
         '-metadata', 'title=ParkLens 智慧停車資訊 Agent 期末報告', '-movflags', '+faststart', str(output)])
    manifest = {'voice':'Microsoft Yating / zh-TW / rate -1','subtitle_timing':'Sentence timing proportional to narration length within each measured audio segment; not word alignment.',
                'slides':len(narration), 'has_actual_demo':args.include_demo, 'duration_seconds':round(offset,3),'chapters':chapters}
    (OUT / 'video_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    chapter_text = '\n'.join(f"{int(x['start_seconds'])//60:02}:{int(x['start_seconds'])%60:02} {x['title']}" for x in chapters)
    (OUT / 'YouTube上傳說明.txt').write_text('標題：ParkLens 智慧停車資訊 Agent｜第 7 組期末專題\n\n說明：\n臺中停車資訊 Agent 與 GIS，加上新北歷史分桶預測比較。繁體中文合成旁白；期末統計截止 2026-12-05 13:21（UTC+8）。臺中 prediction 停用，不宣稱即時預測或抵達成功率。\n'+('片尾為實際操作固定快照 Demo 的錄影。\n' if args.include_demo else '本版本為簡報畫面導覽。\n')+'\n章節：\n'+chapter_text+'\n\n上傳後確認觀看權限、字幕，將實際網址填入交付清單。\n',encoding='utf-8')
    print(json.dumps(manifest,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
