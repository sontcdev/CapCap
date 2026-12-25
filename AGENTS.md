# AGENTS.md — CapCap

Desktop video localization and editing suite for Windows (PySide6). Pipeline: **Prepare → Transcribe (Faster-Whisper / SenseVoice / RapidOCR) → Translate (LLM / Web) → TTS (Piper / Edge TTS) → Preview (libmpv) → Export (FFmpeg)**.

---

## Tech Stack

| Layer / Subsystem | Technologies & Dependencies | Description / Key Details |
| :--- | :--- | :--- |
| **Desktop GUI** | **PySide6 (Qt 6 for Python)** | Main desktop interface, dark theme, timeline editor, custom SVG widgets, `QThread` async workers |
| **Video Playback & Preview** | **libmpv (`libmpv-2.dll`)**, `python-mpv` | Real-time video/audio preview with low latency; Qt Multimedia fallback |
| **Media & Audio Processing** | **FFmpeg / FFprobe**, `pydub`, `soundfile`, `librosa`, `numpy`, `scipy` | Video demuxing/encoding, waveform rendering, multi-track audio mixing, loudness calibration |
| **Vocal Separation & VAD** | **UVR MDX-Net** (`UVR-MDX-NET-Inst_HQ_3.onnx`), **Silero VAD** | BGM/vocal isolation (vocal processor) and voice activity detection via ONNX Runtime |
| **Speech-to-Text (ASR)** | **Faster-Whisper** (`ctranslate2`), **SenseVoice** (`sherpa-onnx`) | Audio transcription with word-level timestamps; CTranslate2 4.6.3+ with optional CUDA 12.8 acceleration |
| **Subtitle OCR** | **RapidOCR** (PP-OCRv4, ONNX Runtime, OpenCV) | Hardcoded video subtitle extraction via text detection/recognition |
| **Speaker Diarization** | **Sherpa-ONNX**, **3D-Speaker** / **PyAnnote ONNX** | Speaker identification, voice embedding matching, and multi-speaker segment assignment |
| **Translation & Polish** | **OpenAI API**, **Google AI Studio (Gemini)**, **Ollama / Local LLM**, **Google Web Translate** | Dynamic Markdown-based system prompts (`app/translation/prompts/*.md`) with dialogue retiming & timeline condensation |
| **Text Normalization** | **`vietnormalizer`** | Vietnamese diacritic handling, numbers, abbreviations, and foreign proper nouns phonetic transliteration |
| **Text-to-Speech (TTS)** | **Piper TTS** (`piper-tts`, ONNX Runtime), **Edge TTS** (`edge-tts`) | Offline neural TTS (Vietnamese `ngochuyen.onnx`, English models) & Microsoft cloud TTS voices |
| **Packaging & Distribution** | **PyInstaller**, **Inno Setup** (`ISCC.exe`) | Standalone Windows x64 executable bundle (`CapCap.spec`) and single-file Windows installer script |
| **Target Environment** | **Windows 10/11 x64**, **Python 3.11 / 3.13** | Desktop application with CUDA 12.8 GPU support (optional on-demand pack) |

---

## Developer Commands & Execution Quirks

- **Virtual environment**: Always activate `venv\Scripts\activate` (Python 3.13 / 3.11).
- **Run GUI**: `python ui/gui.py`
  - **Single-instance mutex trap**: `ui/gui.py` acquires a Win32 mutex (`Local\CapCap.SingleInstance`). If an instance is already running, launching again will exit silently (`code 0`).
  - **Bypass single-instance check**: Pass `--multi`, `--allow-multiple`, `-m`, or set `set CAPCAP_ALLOW_MULTIPLE=1`.
- **Run Worker Server mode**: `python ui/gui.py --worker-server` (or `set CAPCAP_RUN_REMOTE_API_SERVER=1`).
- **Path & FFmpeg setup**: Standalone binaries live in `bin/ffmpeg` and `bin/mpv/libmpv-2.dll`. Run via `run_local_client.bat` or prepend `bin\ffmpeg` to `PATH` before testing CLI media operations.
- **`sys.path` quirk**: `ui/main_window.py` and `worker_adapters` dynamically add `app/` to `sys.path` at runtime (`sys.path.append(APP_PATH)`). When executing standalone Python scripts from root, set `PYTHONPATH=.` or `set PYTHONPATH=.;app` to avoid `ModuleNotFoundError`.
- **Windows Terminal UTF-8 Encoding Quirk**: In PowerShell or Windows CMD, running inline Python scripts or printing Vietnamese text often fails with `UnicodeEncodeError: 'charmap' codec can't encode...`. Always reconfigure stdout to UTF-8 in scripts: `sys.stdout.reconfigure(encoding='utf-8')` or pass environment variable `PYTHONIOENCODING=utf-8`.
- **Quick code verification**: Run `python -m py_compile <file_path>` to verify syntax and imports without opening the Qt GUI.
- **Packaging (PyInstaller & Inno Setup)**:
  - `pyinstaller --clean CapCap.spec` (builds `dist/CapCap`).
  - `python scripts/build_installer.py` (requires Inno Setup `ISCC.exe`; auto-downloads `vc_redist.x64.exe` and compiles the Windows installer).

---

## Architecture & Subsystems

- **UI Thread Safety**: Never execute heavy I/O, AI model inference, LLM requests, or FFmpeg calls on Qt GUI thread. Always use or subclass `QThread` workers located in `ui/worker_adapters/` (`processing_workers.py`, `preview_workers.py`).
- **Translation Prompt System**:
  - `app/translation/prompts/*.md` is the **single source of truth** for all LLM prompts (`subtitle_translation.system.md`, `subtitle_refinement.system.md`, `dubbing_rewrite.system.md`).
  - Templates are loaded dynamically from disk on every request via `prompt_loader.py` with variables `{{source_lang}}`, `{{target_lang}}`, `{{style_clause}}`, `{{action}}`. Do not hardcode prompt text in Python files.
  - **Model Output Contract**: Prompt parser (`parse_numbered_line_items` in `app/translation/srt_utils.py`) strictly expects numbered lines: `N. text`. Models must not produce markdown code blocks, conversational greetings, explanations, or thinking blocks.
  - **Timeline Condensation Engine**: `condense_dialogue_for_timeline` in `app/translation/srt_utils.py` condenses dialogue and strips filler words based on speech duration budget (`~3.2` words/sec).
- **Audio & Subtitle Timing Sync**:
  - In voiceover/TTS (`app/workflows/voice_workflow.py` and `app/audio_mixer.py`), generated TTS audio segments must align with cue timestamps. Never alter or drift cue timing unless explicit condensation/retiming is invoked.
- **Resource Management**:
  - Models live in `models/` (`faster_whisper`, `sensevoice`, `piper`, `piper-en`, `pyannote`). SenseVoice requires `model.int8.onnx` + `tokens.txt`.
  - CUDA acceleration relies on `bin/cuda12_fw` (CTranslate2 4.6.3+ CUDA 12.8 runtime).
  - Runtime caches and session logs are placed in `temp/` (`capcap_runtime.log`).

---

## File I/O & Encoding Rules

- **UTF-8 without BOM**: All files (`.py`, `.srt`, `.json`, `.md`) must strictly be written in UTF-8 without BOM (`encoding="utf-8"`).
- **Non-destructive operations**: Never overwrite source files or existing output files without explicit user consent.

---

## Subtitle Translation & Publishing Workflow (Agent Task Rules)

When assigned subtitle translation, social content generation, or video publishing tasks:

### 1. File Input & Output Conventions
- **Source file**: Use files with `original` in their name (e.g. `<name>_original.srt`), unless specified otherwise.
- **Output placement (Co-located by default)**:
  - **Subtitle file**: Save the translated subtitle in the **same directory as the source original file** (co-located): `<source_dir>/<base>_vi.srt` (strip `_original` suffix). Do not move to a global `outputs/` directory unless explicitly requested by the user.
  - **Social content**: Save in `<source_dir>/outputs/<base>_social_content.md` (or `<source_dir>/<base>_social_content.md`). Create subfolders if missing.
- **Collision rule**: If the output file already exists, **stop and ask the user** for a new version name; never overwrite silently unless explicitly instructed by the user to update/fix.

### 2. Subtitle Translation & TTS Timeline Pacing Rules
- Default source language is Chinese (`zh-Hans`), target is Vietnamese (`vi`).
- Translate fully and faithfully without omitting, summarizing, or inventing details, while strictly respecting timeline duration.
- **TTS Speech Rate & Overlap Prevention (Critical)**:
  - Subtitles are frequently used directly for AI voiceover / TTS (Piper, Edge TTS).
  - **Duration Budget**: Vietnamese speech rate in TTS is ~3.0 - 3.5 words/syllables per second (budget = `max(3, int(duration * 3.2))` words). Never let subtitle sentences exceed cue duration.
  - **Audio Overlap Danger**: If a line is too long, the TTS audio tail spills into the next cue window, overlapping and masking the starting consonant of the next word (e.g. previous sentence tail clipping causes "Đẹp." to sound like "Lè" or "đè").
  - **Compact Dialogue Framing**: Keep narrative lead-ins concise (e.g. `A nói:`, `A đáp:`, `A quát:`, `A hỏi:` instead of verbose descriptions like `A không hề do dự mở miệng nói rằng:`).
  - **Omit Filler Words**: Omit filler particles (`thì`, `mà`, `đó`, `này`, `về cơ bản`) when approaching duration limits.
  - **Short Cue Phonetic Stability**: Single-word or ultra-short cues (e.g. "Đẹp.") must have sufficient context or phrasing (e.g. "Xinh đẹp.") and clean silence ahead of them so TTS models do not clip or swallow phonemes.
- **Proper Noun & Movie Title Preservation (Never Translate English Titles)**:
  - Movie titles, franchise names, superhero/character names, and brands (e.g. `Endgame`, `Avengers`, `Spider-Man`, `Iron Man`, `Thor`, `Thanos`) **MUST remain in original English** in the subtitle text.
  - **NEVER** translate movie titles into Vietnamese in subtitles (e.g. do NOT translate `Endgame` to `Hồi Kết` in `.srt`).
  - Any TTS mispronunciation of English terms must be solved in the pronunciation normalizer / dictionary (`vietnormalizer` or project voice segments), NOT by corrupting the visible subtitle text.
- **Natural Cadence & Formatting**:
  - Place punctuation (commas, periods, colons) accurately to establish natural breathing pauses for TTS cadence.
  - Retain all formatting tags (e.g. `<i>`, `<b>`, `{\an8}`).

### 3. SRT Structure Preservation & Timestamp Integrity
- Maintain **100% identical** cue count, sequential numbering, and timestamps (`HH:MM:SS,mmm --> HH:MM:SS,mmm`) matching the original SRT.
- **Zero timestamp drift**: Never alter, round, merge, split, delete, or reorder cue timestamps during translation.
- **Automated Verification**: Always verify via script assertions that `len(orig) == len(vi)` and that every cue number and timestamp matches 100% before finishing.

### 4. Social Media Content & Split Parts Rules
- Generate content only after `_vi.srt` passes validation.
- **Full Video (YouTube)**:
  - Title optimized for high CTR.
  - Comprehensive description with emotional hook, CTA, and complete timeline chapters (`00:00 - ...`).
  - Hashtag `#MePhimReview` (exact casing).
- **Split Video Parts (Facebook & TikTok)**:
  - When publishing multi-part split videos (`part_01.mp4`, `part_02.mp4`...), always split into **2 separate platform sections**:
    - **📱 Bản TikTok**: Tiêu đề giật gân, caption siêu ngắn (1-2 câu) giật hook ngay lập tức, câu hỏi kích thích thảo luận + hashtag `#MePhimReview #xuhuong #fyp #reviewphim`.
    - **💻 Bản Facebook**: Tiêu đề có icon thu hút, caption ngắn gọn (3-4 câu) chia đoạn thoáng mắt, dẫn dắt cảm xúc người đọc + hashtag `#MePhimReview`.
  - **Caption Length & Brevity (Strict)**: Captions must **never be overly long**. Keep them concise and focused 100% on the core dramatic/plot hook of that specific video part.
  - **No Timestamps in Captions (Strict)**: Never include minute/second timestamp ranges (e.g. do NOT write `(00:00 - 05:19)`) in captions for viewers. Format cleanly as:  
    `Phần [N]: [Tên phần / Nội dung chính ngắn gọn]`

### 5. Thumbnail Creation & Visual Guidelines (High-CTR & Sensational)
- **High-CTR Sensational Style (Phong cách giật gân, dừng ngón tay lướt)**:
  - **Full-Bleed Cinematic Imagery**: Sử dụng ảnh nền tràn viền 100%, không đóng khung hộp nhỏ gây gò bó hay cảm giác bài giảng/slide thuyết trình.
  - **Cận cảnh biểu cảm đắt giá**: Chọn các khung hình có độ căng thẳng/cảm xúc cao nhất (rơi nước mắt, gào thét uất hận, ánh mắt rực lửa, búng tay, vết thương/thương vong, đối đầu cận kề).
  - **Xử lý màu & tương phản**: Tăng Contrast (1.2 - 1.25x), Saturation và phủ dải gradient/vignette tối ở vị trí đặt chữ để bảo đảm tương phản tối đa.
  - **Xóa phụ đề gốc (Zero Subtitle Leakage)**: Luôn crop bỏ tối thiểu 14% phần đáy khung hình để loại bỏ hoàn toàn phụ đề tiếng Trung cứng trước khi ghép ảnh.
- **Tối giản chữ — Loại bỏ chữ rườm rà (Uncluttered)**:
  - **Tuyệt đối KHÔNG** đưa đoạn văn trích dẫn dài, không đưa danh sách tên nhân vật nhỏ xíu, không đưa nhiều hộp thông tin phụ gây rối mắt.
  - Người xem phải đọc và hiểu toàn bộ nội dung thumbnail trong vòng **0.5 giây** trên màn hình điện thoại 2-inch.
- **Tiêu đề giật gân khổng lồ (Giant Hook Text)**:
  - Chỉ gồm 1-2 dòng, độ dài từ **3 đến 6 từ** giật gân, đánh trúng tâm lý tò mò/xót xa/bất ngờ.
  - Cỡ chữ cực lớn (font size 85 - 110pt).
  - Màu sắc: Vàng chanh (`#FFDE00`) / Đỏ tươi (`#E50914`) / Trắng tinh (`#FFFFFF`), có viền đen dày (stroke 8-10px) và hiệu ứng đổ bóng đa hướng (drop shadow) để đọc rõ trên mọi nền ảnh.
- **Huy hiệu & Nhận diện tối giản**:
  - 1 huy hiệu viên thuốc (pill badge) góc trên: `PHẦN [N]` hoặc `BẢN FULL`.
  - 1 hashtag `#MePhimReview` góc đối diện.
- **Định dạng & Kích thước chuẩn**:
  - **Dọc 9:16 (`1080 x 1920`)**: Dành cho TikTok, Facebook Reels, YouTube Shorts.
  - **Ngang 16:9 (`1920 x 1080`)**: Dành cho Facebook Post / Video Feed và YouTube Thumbnail.
- **Thumbnail Creation via Canva**:
  - Khi được yêu cầu làm trên Canva, tổng hợp context và chỉnh sửa trực tiếp trên thiết kế Canva đã cấp (hoặc duplicate trang mới). Trả về direct Canva URL sau khi hoàn tất.

### 6. Verification & Handover Checklist
Before reporting completion, verify:
1. Source file is untouched.
2. Output subtitle is saved in the same directory as original (e.g. `<source_dir>/<base>_vi.srt`) and encoded in UTF-8 without BOM.
3. Cue count, numbering, and timestamps match the original SRT exactly (100% assertion pass).
4. No empty cues and no leftover untranslated Chinese text.
5. All proper nouns and movie titles (e.g. `Endgame`) remain intact in English.
6. Dialogue lengths are calibrated to cue durations to prevent TTS overlap / audio bleed.
7. Social content file contains separate, concise **TikTok** and **Facebook** sections (without time ranges in captions) and a **YouTube** section with chapters, all including `#MePhimReview`.
8. Thumbnails are generated in both 9:16 vertical and 16:9 horizontal, featuring full-bleed emotional visuals, giant 3-6 word sensational hooks, zero subtitle leakage, and uncluttered layout.

