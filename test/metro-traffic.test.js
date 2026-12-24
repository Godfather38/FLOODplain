import test from 'node:test';
import assert from 'node:assert/strict';
import {buildFeed} from '../tools/city-traffic.mjs';
import {visibleTraffic} from '../public/metro-traffic.js';

const now=Date.parse('2026-12-24T12:00:00-07:00');
const Geo='MULTIPOINT ((-110.998123 32.212345),(-110.965 32.234))';
const closure={KeyID:1,jurisdiction:'City of Tucson',headline:'Stone Ave',trafficImpacts:'Road Closed',Geo};
test('TransView traffic stays separate from city closure evidence and keeps separate points',()=>{
  const feed=buildFeed([closure,{...closure,jurisdiction:'ADOT',KeyID:2},
    {...closure,KeyID:3,jurisdiction:'Other',Geo:'POINT (-112 34)'}],null,null,now);
  assert.equal(feed.entries.length,1);
  assert.equal(feed.entries[0].kind,'closed');
  assert.deepEqual(feed.entries[0].parts,[[[-110.998123,32.212345]],[[-110.965,32.234]]]);
  assert.equal(visibleTraffic(feed,now).length,2);
  assert.equal(visibleTraffic(feed,now+46*60000),null);
  assert.equal(visibleTraffic(null,now),null);
  assert.deepEqual(visibleTraffic({checked:now,traffic:[{kind:'incident',name:'x',parts:[[[NaN,0]]]}]},now),[]);
});
test('Incident overlay contains no dispatch text, injury status or identifying numbers',()=>{
  const calls=[{KeyID:940012,headline:'Traffic Incident - Injury',description:'Private dispatch memo',Geo},
    {KeyID:999,headline:'Public assist',Geo}];
  const feed=buildFeed([],[],calls,now);
  assert.deepEqual(feed.entries,[]);
  assert.deepEqual(visibleTraffic(feed,now),[{kind:'incident',name:'Approximate location',parts:[[[-110.998,32.212]]]}]);
  assert.doesNotMatch(JSON.stringify(feed),/940012|Private|Injury/);
});
test('Scheduled work and expired daily windows do not appear as active in the overlay',()=>{
  const job={KeyID:42,Headline:'Broadway',Jurisdiction:'City of Tucson',Geography:Geo,
    StartDate:'12/23/2026 12:00:00 AM',StopDate:'12/25/2026 12:00:00 AM',
    DailyStartTime:'09:30',DailyEndTime:'12:10',EventSubTypes:['ROAD_CLOSED']};
  const feed=buildFeed([],[job,{...job,KeyID:43,DailyStartTime:'14:00',DailyEndTime:'18:00'}],[],now);
  assert.equal(feed.entries.length,1);
  assert.equal(visibleTraffic(feed,now)[0].kind,'workClosure');
  assert.equal(visibleTraffic(feed,now+15*60000).length,0);
});
