import assert from 'node:assert/strict';
import test from 'node:test';
import {sheetStops,snapSheet} from '../public/map-bottom-sheet.js';

test('drawer heights keep at least a third of the map uncovered',()=>{
  for(const h of [260,430,680]) {
    const [peek,mid,large]=sheetStops(h);
    assert.ok(peek<mid && mid<large && large<=h*.66);
  }
});
test('drawer snaps in both directions and a clear short pull advances a stop',()=>{
  const stops=sheetStops(600);
  assert.equal(snapSheet(370,stops,0,200),2);
  assert.equal(snapSheet(170,stops,2,-220),0);
  assert.equal(snapSheet(195,stops,0,27),1);
  assert.equal(snapSheet(174,stops,0,6),0);
  assert.equal(snapSheet(390,stops,2,60),2);
});
