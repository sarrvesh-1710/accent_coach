"""Browse matching L2-ARCTIC transcripts and recordings from local speaker ZIPs."""
from functools import lru_cache
import io
import logging
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
from zipfile import BadZipFile, ZipFile

import soundfile as sf

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[1]
SURREY = ROOT / 'voice_generation/surrey_guides.zip'
SURREY_ROWS = {
    'p226_269': ('They are never here.', '269.wav'),
    'p226_249': ('I should think so, too.', '249.wav'),
    'p226_283': ('He looked very sharp.', '283.wav'),
}
SURREY_REFS = ('236.wav', '246.wav', '278.wav', '295.wav', '318.wav', '323.wav', '335.wav')
SPEAKERS = {
    'Arabic': ('ABA', 'SKA', 'YBAA', 'ZHAA'),
    'Mandarin': ('BWC', 'LXC', 'NCC', 'TXHC'),
    'Hindi': ('ASI', 'RRBI', 'SVBI', 'TNI'),
    'Korean': ('HJK', 'HKK', 'YDCK', 'YKWK'),
    'Spanish': ('EBVS', 'ERMS', 'MBMPS', 'NJS'),
    'Vietnamese': ('HQTV', 'PNV', 'THV', 'TLV'),
}
FEMALE = {'SKA', 'ZHAA', 'LXC', 'NCC', 'SVBI', 'TNI', 'HJK', 'YDCK', 'MBMPS', 'NJS', 'PNV', 'THV'}
MEMBER = re.compile(r'(?:^|/)(wav|transcript)/(arctic_[ab][0-9]{4})\.(wav|txt)$', re.I)
LIMIT = 10 * 1024 * 1024
conversion_slot = threading.Lock()


@lru_cache(maxsize=1)
def catalog(folder):
    speakers, clips = {}, {}
    for language, codes in SPEAKERS.items():
        for code in codes:
            path = folder / f'{code}.zip'
            if not path.is_file():
                continue
            try:
                with ZipFile(path) as archive:
                    audio, transcripts = {}, {}
                    for item in archive.infolist():
                        match = MEMBER.search(item.filename)
                        if not match:
                            continue
                        kind, prompt, extension = (part.lower() for part in match.groups())
                        if kind == 'wav' and extension == 'wav' and 44 < item.file_size <= LIMIT:
                            audio[prompt] = item.filename
                        if kind == 'transcript' and extension == 'txt' and 0 < item.file_size <= 4096:
                            transcripts[prompt] = item.filename
                    rows = {}
                    for prompt in sorted(audio.keys() & transcripts.keys()):
                        text = ' '.join(archive.read(transcripts[prompt]).decode('utf-8-sig', errors='replace').split())
                        if text:
                            rows[prompt] = (text, audio[prompt])
                if rows:
                    clips[code] = (path, rows)
                    speakers[code] = {'code': code, 'language': language,
                                      'voice': 'Female' if code in FEMALE else 'Male'}
            except (BadZipFile, OSError, RuntimeError):
                logging.warning('Could not index L2-ARCTIC speaker %s', code)
    return speakers, clips


def open_catalog():
    setting = os.environ.get('ACCENT_COACH_L2_ARCTIC_DIR')
    speakers, clips = catalog(Path(setting).expanduser().resolve()) if setting else ({}, {})
    surrey = {'code': 'p226', 'language': 'British English (Surrey)', 'voice': 'Male'}
    return {'p226': surrey, **speakers}, {'p226': (SURREY, SURREY_ROWS), **clips}


def clip(archives, speaker, prompt):
    if speaker not in archives or prompt not in archives[speaker][1]:
        raise HTTPException(404, 'This speaker did not record that sentence.')
    path, rows = archives[speaker]
    return path, rows[prompt][1]


def validate_reference(data):
    try:
        info = sf.info(io.BytesIO(data))
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(422, 'Could not read that audio file. Try a WAV, MP3, FLAC, or Ogg file.') from None
    if info.format not in {'WAV', 'WAVEX', 'RF64', 'MP3', 'FLAC', 'OGG'}:
        raise HTTPException(422, 'Choose a WAV, MP3, FLAC, or Ogg file.')
    duration = info.duration
    if duration < 1:
        raise HTTPException(422, f'This clip is {duration:.1f} seconds long. Record at least one second of speech.')
    if duration > 60:
        raise HTTPException(422, f'This clip is {duration:.1f} seconds long. Choose a clip up to 60 seconds.')


def convert(path, member, members, data):
    kit = Path(os.environ.get('ACCENT_COACH_OPENVOICE_ROOT') or
               Path.home() / 'Downloads' / 'accent_voice_starter_kit' / 'accent_voice_baseline').expanduser().resolve()
    python = Path(os.environ.get('ACCENT_COACH_OPENVOICE_PYTHON', '')).expanduser()
    checkpoint = kit / 'models/checkpoints_v2/converter'
    if not python.is_absolute() or not python.is_file() or not all(
            (checkpoint / name).is_file() for name in ('checkpoint.pth', 'config.json')):
        raise HTTPException(503, 'Set the OpenVoice kit folder and accent-voice Python before starting the app.')
    try:
        with tempfile.TemporaryDirectory(prefix='accent-library-') as work, ZipFile(path) as archive:
            folder = Path(work)
            reference, guide, result = (folder / name for name in ('reference.audio', 'guide.wav', 'result.wav'))
            reference.write_bytes(data)
            guide.write_bytes(archive.read(member))
            refs = []
            for index, name in enumerate(members):
                ref = folder / f'guide-{index}.wav'
                ref.write_bytes(archive.read(name))
                refs.append(str(ref))
            completed = subprocess.run(
                [str(python), str(ROOT / 'voice_generation/accent_library_worker.py'),
                 str(kit), str(reference), str(guide), str(result), *refs,
                 *(['--surrey'] if path == SURREY else [])],
                cwd=kit, timeout=150, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if completed.returncode == 2:
                raise HTTPException(422, 'This clip was too quiet or had too little speech. Record again close to the microphone.')
            if completed.returncode:
                logging.error('Accent library converter exited with status %d', completed.returncode)
                raise HTTPException(503, 'OpenVoice could not generate this example. Check your voice environment.')
            with result.open('rb') as wav:
                output = wav.read(LIMIT + 1)
            if len(output) > LIMIT:
                raise HTTPException(503, 'The generated example is too large.')
            return output
    except subprocess.TimeoutExpired:
        raise HTTPException(504, 'OpenVoice took too long. Try a shorter voice reference.') from None
    except (OSError, BadZipFile, KeyError):
        raise HTTPException(503, 'The guide recording or converter is unavailable.') from None


def add_routes(site, current, require, csrf, read_body, shell):
    @site.get('/accent-library')
    def page(request: Request):
        user = current(request)
        if not user:
            return RedirectResponse('/login', status_code=303)
        body = (ROOT / 'voice_generation/accent_library.html').read_text(encoding='utf-8')
        content = shell('Accent library', body, '/accent-library', user)
        content = content.replace('/site-assets/microphone.js?v=', '/site-assets/microphone.js?v=accent2-')
        return HTMLResponse(content.replace('</head>', '<script src="/site-assets/accent_library.js?v=2" defer></script></head>'))

    @site.get('/api/accent-library')
    def list_clips(request: Request):
        require(request)
        speakers, archives = open_catalog()
        return {'speakers': list(speakers.values()), 'prompts': {
            speaker: {prompt: text for prompt, (text, _) in rows.items()}
            for speaker, (_, rows) in archives.items()}}

    @site.get('/api/accent-library/{speaker}/{prompt}/guide')
    def guide(request: Request, speaker: str, prompt: str):
        require(request)
        _, archives = open_catalog()
        path, member = clip(archives, speaker, prompt)
        try:
            with ZipFile(path) as archive:
                data = archive.read(member)
        except (BadZipFile, OSError, KeyError):
            raise HTTPException(503, 'This guide recording is unavailable.') from None
        return Response(data, media_type='audio/wav')

    @site.post('/api/accent-library/{speaker}/{prompt}/convert')
    async def personalize(request: Request, speaker: str, prompt: str):
        user = require(request)
        csrf(request, request.headers.get('X-CSRF-Token'), user['csrf'])
        _, archives = await run_in_threadpool(open_catalog)
        path, member = clip(archives, speaker, prompt)
        rows = archives[speaker][1]
        preferred = [f'arctic_a{i:04}' for i in (236, 246, 278, 295, 318, 323, 335)]
        keys = dict.fromkeys(preferred + sorted(rows))
        members = [rows[key][1] for key in keys if key != prompt and key in rows][:7]
        if speaker == 'p226':
            members = SURREY_REFS
        data = await read_body(request, LIMIT)
        validate_reference(data)
        if speaker == 'p226' and sf.info(io.BytesIO(data)).duration < 3:
            raise HTTPException(422, 'Record at least three seconds for the Surrey voice example.')

        def generate():
            if not conversion_slot.acquire(blocking=False):
                raise HTTPException(429, 'Another example is generating. Try again in a moment.')
            try:
                return convert(path, member, members, data)
            finally:
                conversion_slot.release()

        output = await run_in_threadpool(generate)
        return Response(output, media_type='audio/wav')
