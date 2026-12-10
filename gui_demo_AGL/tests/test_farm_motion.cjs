const test = require('node:test');
const assert = require('node:assert/strict');

global.window = {};
require('../static/farm-motion.js');
const {build, caption, snapshot} = window.FarmMotion;

test('partial inspection follows confirmed ridges, including when scrubbing backwards', () => {
  const calls = [
    {tool:'Robot0__inspect_emergence', input:{start_ridge:0,end_ridge:63}, output:{covered_ridges:[0,1,2,3,4,5,6,7]}},
    {tool:'Robot0__check_status', input:{}, output:{battery_pct:80}},
    {tool:'Robot0__inspect_crop_health', input:{start_ridge:50,end_ridge:55}, output:{covered_ridges:[50,51]}}
  ];
  const actions = build(calls,64);
  assert.equal(caption(actions[1]),'8 of 64 ridges covered');
  assert.equal(actions[2].route.length,0);
  const end = snapshot(actions[1],1).positions.robot;
  assert.equal(Math.floor(end.point[1]*64),7);
  assert.deepEqual(snapshot(actions[2],.5).positions.robot,end);
  assert.deepEqual(snapshot(actions[3],0).positions.robot.point,end.point);
  assert.equal(snapshot(actions[0],1).positions.robot,undefined);
});

test('failed actions, field-only operations and sensor readings never invent vehicle trips', () => {
  const calls = [
    {tool:'TractorApp__plant_seeds',error:true,input:{start_ridge:0,end_ridge:3},output:{error:'Missing base fertilizer'}},
    {tool:'FieldOpsApp__irrigate_ridge',input:{ridge_id:3},output:{irrigated_ridges:[3]}},
    {tool:'SensorApp__read_soil_sensors',input:{},output:{soil_sensors:[{sensor_id:'soil-4'}]}},
    {tool:'TractorApp__form_ridges',input:{ridge_width_m:.7},output:{num_ridges:64}}
  ];
  const [,failed,water,sensor,form] = build(calls,64);
  assert.equal(failed.route.length,0);
  assert.deepEqual(failed.ridges,[]);
  assert.equal(water.actor,null);
  assert.deepEqual(water.ridges,[3]);
  assert.deepEqual(sensor.sensorIds,['soil-4']);
  assert.equal(sensor.route.length,0);
  assert.equal(form.ridges.length,64);
  assert.equal(caption(form),'Whole field');
});
