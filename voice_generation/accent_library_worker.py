"""Generate a personalized guide using the British and ASI demo method."""
from math import gcd
from pathlib import Path
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from accent_consonants import preserve_consonants

RATE = 24000


def read_audio(path, minimum, maximum):
    with sf.SoundFile(path) as f:
        if not minimum <= len(f) / f.samplerate <= maximum:
            raise ValueError(f"{path.name} needs to be {minimum} to {maximum} seconds.")
        rate = f.samplerate
        x = f.read(dtype="float32", always_2d=True).mean(axis=1)
    if not np.isfinite(x).all() or np.sqrt(np.mean(x*x)) < .001:
        raise ValueError(f"Check the recording level in {path.name}.")
    if rate != RATE:
        g = gcd(rate, RATE)
        x = resample_poly(x, RATE // g, rate // g)
    return np.clip(x, -1, 1)


def sections(x, min_frames=25):
    # Find nonquiet frames within each six-second slice. Keep the pauses inside.
    frame = RATE // 50
    padded = np.pad(x, (0, (-len(x)) % frame))
    level = np.sqrt(np.mean(padded.reshape(-1, frame)**2, axis=1))
    threshold = max(.001, np.percentile(level, 95) * .08)
    for start in range(0, len(level), 300):
        active = np.flatnonzero(level[start:start + 300] > threshold)
        if len(active) >= min_frames:
            lo = max(start, start + active[0] - 4) * frame
            hi = min(start + 300, start + active[-1] + 5) * frame
            yield x[lo:hi]



def main():
    surrey = sys.argv[-1] == "--surrey"
    args = sys.argv[1:-1] if surrey else sys.argv[1:]
    kit, reference, guide, result, *source_refs = map(Path, args)
    try:
        target_sections = list(sections(read_audio(reference, 3 if surrey else 1, 60), 50 if surrey else 25))
        if not target_sections:
            return 2
    except (OSError, ValueError, RuntimeError):
        return 2
    source = read_audio(guide, .25, 60)
    extra = [read_audio(path, .25, 60) for path in source_refs]
    sys.path.insert(0, str(kit))
    import torch
    from openvoice.api import ToneColorConverter

    torch.set_num_threads(2)
    checkpoint = kit / 'models/checkpoints_v2/converter'
    device = 'cuda:0' if torch.cuda.is_available() else 'cpu'
    converter = ToneColorConverter(str(checkpoint / 'config.json'), device=device)
    converter.load_ckpt(str(checkpoint / 'checkpoint.pth'))

    def store(name, samples):
        path = result.parent / (name + '.wav')
        sf.write(path, samples, RATE)
        return str(path)

    source_path = store('guide24', source)
    source_se = converter.extract_se([store(f'source{i}', samples) for i, samples in enumerate(extra)] or [source_path])
    target_se = converter.extract_se([store(f'target{i}', samples) for i, samples in enumerate(target_sections)])
    torch.manual_seed(17)
    converted = result.parent / 'converted.wav'
    converter.convert(audio_src_path=source_path, src_se=source_se, tgt_se=target_se,
                      output_path=str(converted), message='@MyShell')
    waveform, rate = sf.read(converted)
    guide_waveform = sf.read(source_path)[0]
    step = gcd(rate, RATE)
    guide_waveform = resample_poly(guide_waveform, rate // step, RATE // step)
    sf.write(result, preserve_consonants(guide_waveform, waveform, rate), rate)
    return 0


if __name__ == '__main__':
    sys.exit(main())
