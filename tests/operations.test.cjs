const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function showCapture(fetchedAt, sourceDate, now) {
  const status = {textContent: '', parentElement: {classList: {toggle: (_name, value) => { status.warning = value; }}}};
  const age = {textContent: ''};
  class Clock extends Date { static now() { return Date.parse(now); } }
  const document = {body: {dataset: {fetchedAt, sourceDate}}, getElementById: id => id === 'capture-status' ? status : age};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../site/assets/operations.js'), 'utf8'), {document, Date: Clock});
  return {status, age};
}

test('current capture is labelled current and includes its age', () => {
  const {status, age} = showCapture('2026-12-04T22:00:00Z', '2026-12-04', '2026-12-05T08:00:00Z');
  assert.equal(status.textContent, 'Capture verified and current');
  assert.equal(status.warning, false);
  assert.match(age.textContent, /10 hours/);
});

test('missing daily execution and old source data become visible warnings', () => {
  for (const [capture, source] of [['2026-12-02T22:00:00Z', '2026-12-04'], ['2026-12-04T22:00:00Z', '2026-11-20']]) {
    const {status} = showCapture(capture, source, '2026-12-05T08:00:00Z');
    assert.equal(status.warning, true);
    assert.equal(status.textContent, 'Refresh needs attention');
  }
});

test('future or malformed timestamps never display a healthy capture', () => {
  for (const stamp of ['2027-01-01T00:00:00Z', 'invalid']) {
    assert.equal(showCapture(stamp, '2026-12-04', '2026-12-05T08:00:00Z').status.warning, true);
  }
});
