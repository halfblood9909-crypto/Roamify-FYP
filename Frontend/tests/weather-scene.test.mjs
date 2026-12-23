import test from 'node:test';
import assert from 'node:assert/strict';
import {weatherScene} from '../lib/weather-scene.mjs';
test('Open-Meteo daily codes select the appropriate landscape',()=>{
 for(const [kind,codes] of Object.entries({
  sunny:[0],partly:[1,2],cloudy:[3],fog:[45,48],drizzle:[51,53,55,56,57],
  rain:[61,63,65,66,67,80,81,82],snow:[71,73,75,77,85,86],storm:[95,96,97,99],
  unknown:[null,undefined,'0',100,-1]
 }))for(const code of codes)assert.equal(weatherScene(code),kind);
});
