import json, subprocess
from pathlib import Path
from glob import glob

root=Path.cwd()
out=root/'scratch/asr-benchmark'
clips=[]
for i, video in enumerate(sorted((root/'input').rglob('*.mp4')), 1):
    for start in (30,330,630,930):
        name=f'v{i}_{start}'
        subprocess.run(['bin/ffmpeg/ffmpeg.exe','-y','-v','error','-ss',str(start),'-i',str(video),'-t','30','-vn','-ac','1','-ar','16000',str(out/f'{name}.wav')],check=True)
        clips.append(dict(name=name,start=start,video=str(video),srt=str(video.with_stem(video.stem+'_original').with_suffix('.srt'))))
(out/'clips.json').write_text(json.dumps(clips,ensure_ascii=False),encoding='utf-8')
