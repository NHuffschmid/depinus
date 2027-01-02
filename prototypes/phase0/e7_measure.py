"""E7: measures Web MIDI playback timing in Chrome through a loopback port

Usage: python e7_measure.py [--load-cores N] [--long]
"""
import argparse
import functools
import json
import os
import statistics
import subprocess
import threading
import time
from collections import defaultdict, deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import mido

import loopback
from e3_measure import expected_notes, test_files


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def measure(url, path, strategy, visible=False):
    input_name, _ = loopback.loopback_ports()
    received = []

    def on_message(message):
        if message.type in ('note_on', 'note_off'):
            received.append((time.perf_counter(), tuple(message.bytes())))

    with mido.open_input(input_name, callback=on_message):
        driver = subprocess.run(
            ['node', str(loopback.HERE / 'e7_drive.js'), url, str(path), 'Pianoteq', strategy],
            capture_output=True, text=True, timeout=900,
            env={**os.environ, 'PHASE0_VISIBLE': '1' if visible else '0'})
        time.sleep(0.5)
    if driver.returncode:
        return {'error': driver.stderr.strip()[-400:]}
    info = json.loads(driver.stdout.strip().splitlines()[-1])

    expected = expected_notes(path)
    # match by content, so that reordered notes can be counted instead of failing the run
    arrivals = defaultdict(deque)
    for arrival, data in received:
        arrivals[data].append(arrival)
    if sorted(data for _, data in received) != sorted(data for _, data in expected):
        return {**info, 'error': f'received {len(received)} of {len(expected)} notes'}
    offsets = [arrivals[data].popleft() - nominal for nominal, data in expected]
    swapped = [(a, b) for a, b in zip(received, expected) if a[1] != b[1]]
    # a swap matters if a note-on and note-off of the same pitch change places
    same_pitch = sum(a[1][1] == b[1][1] for a, b in swapped)
    middle = statistics.median(offsets)
    deviations = [abs(offset - middle) * 1000 for offset in offsets]
    return {
        **info,
        'notes': len(expected),
        'median_ms': round(statistics.median(deviations), 2),
        'p95_ms': round(loopback.percentile(deviations, 0.95), 2),
        'max_ms': round(max(deviations), 2),
        'over_30ms': sum(value > 30 for value in deviations),
        'outliers_at_s': sorted({round(nominal) for (nominal, _), value
                                 in zip(expected, deviations) if value > 30}),
        'out_of_order': len(swapped),
        'out_of_order_same_pitch': same_pitch,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--load-cores', type=int, default=0)
    parser.add_argument('--long', action='store_true', help='7 minutes, beyond intensive throttling')
    parser.add_argument('--repeat-audio', type=int, default=0,
                        help='only repeat the loaded runs with the silent tone')
    options = parser.parse_args()

    folder = loopback.RESULTS / 'e7'
    folder.mkdir(parents=True, exist_ok=True)
    if options.repeat_audio:
        runs = [(name, path, 'lookahead-audio', options.load_cores, False)
                for name, path in test_files().items()] * options.repeat_audio
    elif options.long:
        path = folder / 'long.mid'
        loopback.synthetic_file(path, seconds=420)
        runs = [('long', path, 'lookahead-audio', 0, False)]
    else:
        files = test_files()
        runs = [(name, path, 'lookahead', 0, False) for name, path in files.items()]
        # plain timers are throttled to one per second in hidden tabs: use a short file
        short = folder / 'short.mid'
        loopback.synthetic_file(short, seconds=5)
        runs.append(('short', short, 'timeout', 0, False))
        if options.load_cores:
            cores = options.load_cores
            for name, path in files.items():
                runs += [(name, path, 'lookahead', cores, False),
                         (name, path, 'lookahead', cores, True),
                         (name, path, 'lookahead-audio', cores, False)]

    handler = functools.partial(QuietHandler, directory=str(loopback.HERE / 'e7_web'))
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://localhost:{server.server_address[1]}/index.html'

    results = []
    for name, path, strategy, cores, visible in runs:
        if cores:
            with loopback.CpuLoad(cores):
                result = measure(url, path, strategy, visible)
        else:
            result = measure(url, path, strategy, visible)
        row = {'file': name, 'strategy': strategy, 'load_cores': cores, **result}
        print(json.dumps(row), flush=True)
        results.append(row)
    output = 'long.json' if options.long else 'repeat.json' if options.repeat_audio else 'results.json'
    (folder / output).write_text(json.dumps(results, indent=1))
    server.shutdown()


if __name__ == '__main__':
    main()
