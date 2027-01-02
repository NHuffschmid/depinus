"""E4: measures input-to-output latency of each engine through a loopback port

Usage: python e4_measure.py [--load-cores N]
"""
import argparse
import json
import random
import statistics
import subprocess
import time

import mido

import loopback

ENGINES = ['python', 'node', 'electron']
KEYS = 200


def measure(engine):
    input_name, output_name = loopback.loopback_ports()
    pressed = {}
    latencies = []

    def on_message(message):
        now = time.perf_counter()
        if message.type == 'note_on' and message.velocity > 0:
            if message.channel == 0:
                pressed[message.note] = now
            elif message.channel == 1 and message.note in pressed:
                latencies.append((now - pressed.pop(message.note)) * 1000)

    arguments, extra = loopback.command(engine, 'e4_respond_python.py', 'e4_respond_node.js')
    environment = loopback.child_environment(PHASE0_INPUT=input_name, PHASE0_OUTPUT=output_name, **extra)
    generator = random.Random(1)
    with mido.open_input(input_name, callback=on_message), mido.open_output(output_name) as output:
        responder = subprocess.Popen(arguments, env=environment, text=True,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while responder.stdout.readline().strip() != 'ready':
                if responder.poll() is not None:
                    return {'error': 'responder ended early'}
            time.sleep(0.5)
            for index in range(KEYS):
                note = index % 100
                output.send(mido.Message('note_on', note=note, velocity=1))
                time.sleep(generator.uniform(0.05, 0.12))
                output.send(mido.Message('note_off', note=note))
            output.send(mido.Message('note_on', note=127, velocity=1))
            responder.wait(timeout=20)
        finally:
            if responder.poll() is None:
                responder.kill()

    if not latencies:
        return {'error': 'no responses'}
    return {
        'answered': len(latencies),
        'median_ms': round(statistics.median(latencies), 2),
        'p95_ms': round(loopback.percentile(latencies, 0.95), 2),
        'max_ms': round(max(latencies), 2),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--load-cores', type=int, default=0)
    options = parser.parse_args()

    results = []
    for cores in sorted({0, options.load_cores}):
        for engine in ENGINES:
            if cores:
                with loopback.CpuLoad(cores):
                    result = measure(engine)
            else:
                result = measure(engine)
            row = {'load_cores': cores, 'engine': engine, **result}
            print(json.dumps(row), flush=True)
            results.append(row)
    (loopback.RESULTS / 'e4').mkdir(parents=True, exist_ok=True)
    (loopback.RESULTS / 'e4' / 'results.json').write_text(json.dumps(results, indent=1))


if __name__ == '__main__':
    main()
