# Phase 0 prototypes

Throwaway code for phase 0 of the
[migration plan](../../docs/typescript-migration-plan.md). The measured results
are in [phase0-results.md](../../docs/phase0-results.md). Keep this folder
until phase 3: `lib/` is the starting point for phase 1, and `usb_test.py` is
the hardware check.

## Setup

Use the Python environment of the repository (`venv`, see
[HowToBuild.md](../../HowToBuild.md)) and run `npm install` in the repository
root, in this folder and in `e1_electron`.

Timing tests need a virtual loopback port. The default is a port whose name
starts with `Pianoteq`; set `PHASE0_LOOPBACK` to use another one. Make sure no
synthesizer is connected to it.

## Tests

| Command (run in this folder) | Question |
| --- | --- |
| `python e2_ports.py` and `node e2_ports.js` | E2: port names |
| `../../node_modules/.bin/electron e1_electron` | E1: load in a `utilityProcess` |
| `python e3_measure.py --load-cores 6` | E3: playback timing |
| `python e4_measure.py --load-cores 6` | E4: input latency |
| `python e5_dump_mido.py` and `node e5_compare.js` | E5: MIDI file reading |
| `python e6_measure.py` | E6: port removal (Windows, loopMIDI closed) |
| `python e7_measure.py --load-cores 6` | E7: Web MIDI (Windows, Chrome) |
| `python usb_test.py --unplug` | Short audible test through the USB adapter |
| `node timer_resolution.js` | Granularity of waits |

The `-high` engines of `e3_measure.py` (`--engines node-high electron-high`)
run with raised process priority.

## Linux and Raspberry Pi

The ALSA port `Midi Through` works as loopback:

```bash
source ../../venv/bin/activate
export PHASE0_LOOPBACK="Midi Through"
python e2_ports.py && node e2_ports.js
../../node_modules/.bin/electron e1_electron
python e3_measure.py --load-cores 3 --engines python node electron node-high electron-high
python e4_measure.py --load-cores 3
```

Raising the priority usually needs extra rights on Linux. The `-high` runs
then fail, which is itself a result worth noting.
