"""E3: measures playback timing of each engine through a loopback port

Usage: python e3_measure.py [--load-cores N]
"""
import argparse
import json
import sqlite3
import statistics
import subprocess
import time

import mido

import loopback

ENGINES = ['python', 'node', 'electron']


def test_files():
    folder = loopback.RESULTS / 'e3'
    folder.mkdir(parents=True, exist_ok=True)
    synthetic = folder / 'synthetic.mid'
    loopback.synthetic_file(synthetic)

    database = sqlite3.connect((loopback.ROOT / 'depinus.db').as_uri() + '?mode=ro', uri=True)
    row = database.execute("SELECT midifile FROM composition WHERE name LIKE '%Don Juan%'").fetchone()
    database.close()
    excerpt = folder / 'excerpt.mid'
    loopback.excerpt_file(bytes(row[0]), excerpt)
    return {'synthetic': synthetic, 'excerpt': excerpt}


def expected_notes(path):
    notes = []
    now = 0.0
    for message in mido.MidiFile(path):
        now += message.time
        if message.type in ('note_on', 'note_off'):
            notes.append((now, tuple(message.bytes())))
    return notes


def measure(engine, path):
    input_name, output_name = loopback.loopback_ports()
    received = []

    def on_message(message):
        if message.type in ('note_on', 'note_off'):
            received.append((time.perf_counter(), tuple(message.bytes())))

    arguments, extra = loopback.command(engine, 'e3_send_python.py', 'e3_send_node.js')
    environment = loopback.child_environment(PHASE0_MIDI=str(path), PHASE0_OUTPUT=output_name, **extra)
    with mido.open_input(input_name, callback=on_message):
        subprocess.run(arguments, env=environment, check=True, timeout=180,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)

    expected = expected_notes(path)
    if [data for _, data in received] != [data for _, data in expected]:
        return {'error': f'received {len(received)} of {len(expected)} notes or wrong order'}

    offsets = [arrival - nominal for (arrival, _), (nominal, _) in zip(received, expected)]
    middle = statistics.median(offsets)
    deviations = [abs(offset - middle) * 1000 for offset in offsets]
    tenth = len(offsets) // 10
    drift = (statistics.median(offsets[-tenth:]) - statistics.median(offsets[:tenth])) * 1000
    return {
        'notes': len(expected),
        'median_ms': round(statistics.median(deviations), 2),
        'p95_ms': round(loopback.percentile(deviations, 0.95), 2),
        'p99_ms': round(loopback.percentile(deviations, 0.99), 2),
        'max_ms': round(max(deviations), 2),
        'over_30ms': sum(value > 30 for value in deviations),
        'outliers_at_s': [round(nominal, 1) for (nominal, _), value
                          in zip(expected, deviations) if value > 30],
        'drift_ms': round(drift, 2),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--load-cores', type=int, default=0)
    parser.add_argument('--engines', nargs='+', default=ENGINES)
    parser.add_argument('--repeat', type=int, default=1)
    parser.add_argument('--only-loaded', action='store_true')
    parser.add_argument('--output', default='results.json')
    options = parser.parse_args()
    files = test_files()

    results = []
    runs = [] if options.only_loaded else [(name, 0) for name in files]
    if options.load_cores:
        runs += [(name, options.load_cores) for name in files]
    for name, cores in runs * options.repeat:
        for engine in options.engines:
            if cores:
                with loopback.CpuLoad(cores):
                    result = measure(engine, files[name])
            else:
                result = measure(engine, files[name])
            row = {'file': name, 'load_cores': cores, 'engine': engine, **result}
            print(json.dumps(row), flush=True)
            results.append(row)
    (loopback.RESULTS / 'e3' / options.output).write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
