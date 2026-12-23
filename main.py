import argparse
import librosa
import numpy as np
import soundfile as sf
import os

# === CONFIGURATION - customize these values for your use case===
SILENCE_THRESH = 0.02       # Volume threshold (RMS)
MIN_SILENCE_LEN_SEC = 2.0   # Minimum silence length
MIN_SONG_LEN_SEC = 60.0     # Ignore chunks shorter than this
MERGE_GAP_SEC = 5.0         # Merge gaps smaller than this

def parse_args():
    parser = argparse.ArgumentParser(description="Extract songs from a stereo WAV file based on silence detection.")
    parser.add_argument('-i', '--input-file', type=str, required=True, help='Path to input WAV file')
    parser.add_argument('-o', '--output-dir', type=str, default=None, help='Directory to save extracted songs (default: input file directory)')
    parser.add_argument('-p', '--prefix', type=str, default='', help='Text to attach before auto index-based file name')
    return parser.parse_args()

def main():
    args = parse_args()
    input_file = args.input_file
    output_dir = args.output_dir
    if output_dir is None:
        output_dir = os.path.dirname(os.path.abspath(input_file))
    prefix = args.prefix
    input_stem = os.path.splitext(os.path.basename(input_file))[0]

    print(f"Processing {input_file}, saving tracks to {os.path.join(output_dir, f'{prefix}{input_stem}_track_XX.wav')}")

    # === LOAD AUDIO IN STEREO ===
    y_stereo, sr = sf.read(input_file, always_2d=True)
    y_mono = y_stereo.mean(axis=1)  # Mix down for RMS-based silence detection

    # === CALCULATE RMS OVER MONO ===
    frame_length = int(sr * 0.1)  # 100 ms
    hop_length = frame_length
    rms = librosa.feature.rms(y=y_mono, frame_length=frame_length, hop_length=hop_length)[0]

    # === FIND NON-SILENT SEGMENTS ===
    frames = np.where(rms > SILENCE_THRESH)[0]
    if len(frames) == 0:
        raise ValueError("No non-silent regions detected!")

    times = librosa.frames_to_time(frames, sr=sr, hop_length=hop_length)
    segments = []
    start = times[0]
    prev = times[0]

    for t in times[1:]:
        if t - prev > MERGE_GAP_SEC:
            segments.append((start, prev))
            start = t
        prev = t
    segments.append((start, prev))

    # === EXPORT SONGS FROM ORIGINAL STEREO AUDIO ===
    os.makedirs(output_dir, exist_ok=True)

    track_num = 1
    for start, end in segments:
        duration = end - start
        if duration < MIN_SONG_LEN_SEC:
            continue
        start_sample = int(start * sr)
        end_sample = int(end * sr)
        chunk = y_stereo[start_sample:end_sample]
        out_path = os.path.join(output_dir, f"{prefix}{input_stem}_track_{track_num:02d}.wav")
        sf.write(out_path, chunk, sr)
        print(f"Exported {out_path} [{duration:.2f} sec]")
        track_num += 1

    print("Done.")

if __name__ == "__main__":
    import sys
    try:
        main()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
