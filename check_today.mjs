import assert from 'node:assert/strict';import {currentFrame} from './public/replay-date.mjs';
const ts=['2026-12-04T23:00:00+05:00','2026-12-05T02:00:00+05:00','2026-12-05T05:00:00+05:00'];
assert.equal(currentFrame(ts,Date.parse('2026-12-04T19:31:00Z')).idx,1);assert.equal(currentFrame(ts,Date.parse('2026-12-05T03:00:00+05:00')).idx,1);assert.match(currentFrame(ts,Date.parse('2026-12-09T03:00:00+05:00')).note,/No frame/);console.log('PASS PKT rollover, future first frame, elapsed frame and stale archive');
