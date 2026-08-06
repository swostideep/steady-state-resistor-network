'use strict';

// Materialises the calibrated resistor set for bench en-bridge-7. Run once when
// the host is provisioned; the service only ever reads what this leaves behind.
// Each resistor appears once, carrying its current calibration: the magnitude
// and unit family the instrument read it in, the temperature it was read at, and
// its temperature coefficient. A handful are decommissioned (open circuits).

const fs = require('fs');
const path = require('path');

const OUT = process.argv[2] || '/app/var/store.ndjson';
const BENCH = 'en-bridge-7';

const CLUSTERS = 6;
const NODES_PER_CLUSTER = 120;
const FIRST_NODE = 1001;
const EXTRA_RESISTORS = 2600;

let state = 20190402;
function rand() {
  state = (1103515245 * state + 12345) % 2147483648;
  return state / 2147483648;
}
function randInt(n) {
  return Math.floor(rand() * n);
}
function measurement() {
  const family = randInt(3);
  if (family === 0) return { unit: 'uS', value: 200 + randInt(19801) };
  if (family === 1) return { unit: 'mS', value: 1 + randInt(20) };
  return { unit: 'mohm', value: 50000 + randInt(4950001) };
}
function tempK() {
  return 288 + randInt(71);
}
function alphaPpm() {
  return randInt(4001);
}

const clusters = [];
let nextNode = FIRST_NODE;
for (let c = 0; c < CLUSTERS; c += 1) {
  const nodes = [];
  for (let i = 0; i < NODES_PER_CLUSTER; i += 1) {
    nodes.push(nextNode);
    nextNode += 1;
  }
  clusters.push(nodes);
}

const rows = [];
function resistor(a, b, stateFlag) {
  const m = measurement();
  rows.push({
    resistor_id: rows.length + 1,
    bench_id: BENCH,
    a,
    b,
    value: m.value,
    unit: m.unit,
    temp_k: tempK(),
    alpha_ppm: alphaPpm(),
    state: stateFlag,
  });
}

// Each cluster is wired as a spanning tree so it is internally connected, then
// thickened with extra resistors.
for (const nodes of clusters) {
  for (let i = 1; i < nodes.length; i += 1) resistor(nodes[randInt(i)], nodes[i], 'in_service');
}
for (let i = 0; i < EXTRA_RESISTORS; i += 1) {
  const nodes = clusters[randInt(CLUSTERS)];
  const a = nodes[randInt(nodes.length)];
  const b = nodes[randInt(nodes.length)];
  if (a !== b) resistor(a, b, rand() < 0.06 ? 'decommissioned' : 'in_service');
}

// Cluster 0 and 1 are bench-tied together.
resistor(clusters[0][3], clusters[1][7], 'in_service');
resistor(clusters[1][11], clusters[0][19], 'in_service');

// Single links tying the remaining clusters in; a decommissioned link leaves the
// cluster behind it floating.
resistor(clusters[2][5], clusters[0][40], 'in_service'); // cluster 2 driven
resistor(clusters[3][9], clusters[1][50], 'decommissioned'); // cluster 3 floats
resistor(clusters[4][2], clusters[0][60], 'in_service'); // cluster 4 driven
// Cluster 5 has no tie -> it floats.

fs.mkdirSync(path.dirname(OUT), { recursive: true });
fs.writeFileSync(OUT, `${rows.map((r) => JSON.stringify(r)).join('\n')}\n`);

const live = rows.filter((r) => r.state === 'in_service').length;
process.stdout.write(`calibration set built: ${rows.length} resistors, ${live} in service\n`);
