import test from 'node:test';
import assert from 'node:assert/strict';
import {matchSeat} from '../lib/seat-match.ts';

test('incomplete supplier listings never highlight blank map labels',()=>{
  const plan={blocks:[{id:1}], shapes:[{}, {section:'A-1'}, {section:'A1'}]};
  for(const offer of [{},{block:null},{blockId:'1',block:'A1'},{section:undefined,category:null}])
    assert.equal(matchSeat(offer,plan).key,'');
  assert.equal(matchSeat({block:' Block A-1 '},plan).key,'a-1');
  assert.equal(matchSeat({section:'A1'},plan).key,'a1');
  assert.equal(matchSeat({},null).key,'');
});
