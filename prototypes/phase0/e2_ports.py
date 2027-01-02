"""E2: prints the port names reported by mido as JSON"""
import json

import mido

print(json.dumps({'inputs': mido.get_input_names(), 'outputs': mido.get_output_names()}))
