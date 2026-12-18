"""Convert Shimadzu XTAS files matching the ss-test2 record layout to CSV."""
import argparse
import csv
import math
import struct
from pathlib import Path

RECORD_SIZE = 54
CHANNEL_MARKER = b'\x02\x00\x00\x00'


def extract_xtas(path):
    data = Path(path).read_bytes()
    candidates = []
    pos = data.find(CHANNEL_MARKER, 37)
    while pos != -1:
        start = pos - 33
        if start >= 13 and data[start:start+4] == b'\x00'*4:
            count = struct.unpack_from('<I', data, start-13)[0]
            if 2 <= count <= (len(data)-start)//RECORD_SIZE:
                rows = []
                previous = -1.0
                for i in range(count):
                    p = start + i*RECORD_SIZE
                    t, d = struct.unpack_from('<ff', data, p)
                    load, disp = struct.unpack_from('<ff', data, p+37)
                    if (data[p+33:p+37] != CHANNEL_MARKER
                        or data[p+4:p+8] != data[p+41:p+45]
                        or not all(map(math.isfinite, (t, load, disp)))
                        or t <= previous):
                        break
                    rows.append((t, load, disp))
                    previous = t
                if len(rows) == count:
                    candidates.append(rows)
        pos = data.find(CHANNEL_MARKER, pos+1)
    if len(candidates) != 1:
        raise ValueError(f'Expected one valid measurement block; found {len(candidates)}. Unsupported or ambiguous XTAS layout.')
    return candidates[0]


def convert(path, output_dir=None, overwrite=False):
    path = Path(path)
    rows = extract_xtas(path)
    target = (Path(output_dir) / path.name if output_dir else path).with_suffix('.csv')
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('w' if overwrite else 'x', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Time_s', 'Load_N', 'Displacement_mm'])
        writer.writerows(([format(v, '.9g') for v in row] for row in rows))
    print(f'{path.name}: {len(rows)} measurements -> {target}')
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='XTAS file or folder')
    parser.add_argument('-o', '--output-dir', type=Path)
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    if args.source.is_dir():
        files = sorted(p for p in args.source.iterdir() if p.is_file() and p.suffix.lower() == '.xtas')
    elif args.source.is_file() and args.source.suffix.lower() == '.xtas':
        files = [args.source]
    else:
        parser.error('Source must be an existing XTAS file or folder')
    if not files:
        parser.error('No XTAS files found')
    failed = 0
    for path in files:
        try:
            convert(path, args.output_dir, args.overwrite)
        except (ValueError, OSError) as exc:
            failed += 1
            print(f'FAILED {path.name}: {exc}')
    return int(failed > 0)


if __name__ == '__main__':
    raise SystemExit(main())
