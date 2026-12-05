"""Package only the reviewed final handover artifacts, never authoring caches."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FINAL = ROOT / 'final'
RELEASE = FINAL / 'release'


def main():
    folders = ('paper', 'report', 'infographic', 'logs')
    files = list(FINAL.glob('*.md')) + [FINAL / 'SUBMISSION_TEXT.txt']
    for folder in folders:
        files.extend(x for x in (FINAL / folder).glob('*') if x.is_file() and x.suffix in {'.md','.docx','.pdf','.png'})
    files.extend((FINAL / 'presentation/deliverables').glob('*.pptx'))
    files += [FINAL / 'presentation/逐頁口播稿.md', FINAL / 'presentation/narration.json']
    files += [FINAL / ('video/'+n) for n in ('ParkLens_Final_Presentation.mp4','ParkLens_Final_Presentation.srt','video_manifest.json','VIDEO_VALIDATION.md','YouTube上傳說明.txt')]
    files.extend(p for p in (FINAL / 'video/qa').glob('*') if p.is_file() and p.suffix in {'.json','.log','.png','.srt'})
    files.extend((FINAL / 'deployment/release').glob('*.zip'))
    files.extend((FINAL / 'deployment/release').glob('*.manifest.json'))
    files.extend((FINAL / 'deployment/release').glob('*.sha256'))
    files += [FINAL / 'deployment/README.md',FINAL / 'deployment/deployment_validation.json', FINAL / 'deployment/release_manifest.json']
    files += [p for p in (FINAL / 'evidence').rglob('*') if p.is_file() and p.suffix in {'.json','.csv','.png','.svg','.log','.jsonl'}]
    files = sorted(set(files))
    missing = [str(x) for x in files if not x.is_file()]
    if missing:
        raise FileNotFoundError('\n'.join(missing))
    RELEASE.mkdir(exist_ok=True)
    target = RELEASE / 'ParkLens_Final_Deliverables_20261205.zip'
    source_zip = FINAL / 'deployment/release/ParkLens_Final_Source_20261205.zip'
    contents = {}
    with zipfile.ZipFile(source_zip) as source:
        for name in source.namelist():
            if not name.endswith('/'):
                contents[name.removeprefix('ParkLens_Final_Source/')] = source.read(name)
    for path in files:
        contents['final/' + path.relative_to(FINAL).as_posix()] = path.read_bytes()
    contents['START_HERE.md'] = ('# ParkLens 期末交付包\n\n'
        '成果、完成狀態與外部發布缺口請先閱讀 [final/README.md](final/README.md)。\n\n'
        '可直接在本解壓目錄依 [固定快照 Demo 啟動說明](final/deployment/README.md) 安裝與啟動。'
        '本包已含原始碼與兩份展示快照；完整歷史資料未包含。\n\n'
        '影片位於 final/video/，報告位於 final/paper/ 和 final/report/，'
        '簡報位於 final/presentation/deliverables/。四個模型及實驗交接另封裝在 final/deployment/release/。\n'
        '此包為本機可審閱成果，並不代表 GitHub、Demo、YouTube 或 iLearning 已發布／繳交。\n').encode('utf-8')
    entries = []
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for relative, content in sorted(contents.items()):
            entries.append({'path':relative,'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest()})
            z.writestr('ParkLens_Final/'+relative, content)
        z.writestr('ParkLens_Final/deliverables_manifest.json',json.dumps({'files':entries},ensure_ascii=False,indent=2))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        for item in entries:
            assert hashlib.sha256(z.read('ParkLens_Final/'+item['path'])).hexdigest()==item['sha256']
    result={'file':target.name,'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'files':len(entries),'zip_crc_and_all_member_sha256':'PASS'}
    (RELEASE/'release_manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
