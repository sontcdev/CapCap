import json
from pathlib import Path
from ocr_processor import transcribe_video_ocr

out=Path(__file__).parent
clips=json.loads((out/'clips.json').read_text(encoding='utf-8'))
for clip in clips:
    start=clip['start']
    try:
        result=transcribe_video_ocr(clip['video'],fps=5,start_seconds=start,end_seconds=start+30)
        (out/f"{clip['name']}_ocr.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    except Exception as exc:
        print(clip['name'], repr(exc),flush=True)
