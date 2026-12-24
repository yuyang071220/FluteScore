"""Prepare a blind input folder or score one system's response folder."""
import argparse
import csv
import math
from pathlib import Path
import sys

from scipy.io.wavfile import write

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))
from benchmark import CASES, SR, generate

PILOT = (2, 14, 17)


def read_predictions(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = csv.reader(stream)
        if next(rows, []) != ['start_s', 'source_midi']:
            raise ValueError(f'{path}: expected start_s,source_midi')
        result = []
        for line, row in enumerate(rows, 2):
            if not row:
                continue
            try:
                a, p = row
                a, p = float(a), int(p)
                if not math.isfinite(a) or a < 0 or not 0 <= p <= 127:
                    raise ValueError
            except ValueError:
                raise ValueError(f'{path}:{line}: invalid timestamp or MIDI pitch') from None
            result.append((a,p))
        return result


def metrics(ref, pred):
    # All reference onsets in this set are at least 250 ms apart.
    hits = sum(any(abs(a-t) <= .0500001 and p == n for a,p in pred) for t,n in ref)
    return len(ref),len(pred),hits


def report(key, n, m, h):
    return [key,n,m,h,round(h/max(1,m),4),round(h/n,4),round(2*h/(n+m),4)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare','score'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--pilot', action='store_true')
    args = parser.parse_args()
    if args.action == 'prepare':
        args.folder.mkdir(parents=True, exist_ok=False)
        (args.folder/'PROMPT.txt').write_bytes(Path(__file__).with_name('PROMPT.txt').read_bytes())
    rows = []
    for i in (PILOT if args.pilot else range(1,3*len(CASES)+1)):
        k,j = divmod(i-1,3)
        name = f'clip_{i:02d}'
        audio, ref = generate(CASES[k],(-2,0,3)[j])
        if args.action == 'prepare':
            write(args.folder/(name+'.wav'),SR,audio)
        else:
            path = args.folder/(name+'.csv')
            if not path.is_file():
                parser.error(f'Missing {path}. Record incomplete runs separately.')
            rows.append(report(name,*metrics(ref,read_predictions(path))))
    if rows:
        rows.append(report('micro',*[sum(row[i] for row in rows) for i in (1,2,3)]))
        csv.writer(sys.stdout).writerows([
            ['clip','expected','predicted','hits','precision','recall','f1'],*rows])


if __name__ == '__main__':
    main()
