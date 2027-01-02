// How long does a 10 ms wait really take? Silent, runs a few seconds
const { performance } = require('perf_hooks');

async function main() {
  const waits = [];
  for (let i = 0; i < 100; i++) {
    const before = performance.now();
    await new Promise(resolve => setTimeout(resolve, 10));
    waits.push(performance.now() - before);
  }
  waits.sort((a, b) => a - b);
  console.log(`setTimeout(10): median ${waits[50].toFixed(1)} ms, max ${waits[99].toFixed(1)} ms`);
}

main();
