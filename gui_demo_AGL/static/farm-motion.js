// Coordinates are fractions of the illustrated field: x along a ridge, z across ridges.
window.FarmMotion = (() => {
  const mobile = {TractorApp:'tractor', Robot0:'robot', Mavic3M:'mavic', Matrice4T:'matrice'};
  const homes = {tractor:[.67,-.21], robot:[.28,-.24], mavic:[.35,-.25], matrice:[.44,-.25]};
  const work = {
    plant_seeds:'planted_ridges', replant_seeds:'replanted_ridges', harvest:'harvested_ridges',
    apply_fertilizer:'fertilized_ridges', apply_fungicide:'sprayed_ridges', apply_pesticide:'sprayed_ridges',
    incorporate_residue:'ridge_ids', mechanical_weed_control:'treated_ridges',
    fly_survey:'surveyed_ridges', inspect_crop_health:'covered_ridges', inspect_emergence:'covered_ridges',
    inspect_pests:'covered_ridges', irrigate:'irrigated_ridges', irrigate_range:'irrigated_ridges',
    irrigate_ridge:'irrigated_ridges', apply_fertigation:'fertigated_ridges'
  };
  const wholeField = new Set(['form_ridges','base_fertilize','level']);
  function asset(app, method) {
    if (mobile[app]) return mobile[app];
    if (app === 'SensorApp') return method.includes('canopy') ? 'canopy' : method.includes('soil') ? 'soil' : null;
    if (app === 'FarmWorldApp' && ['store_grain','dry_grain','get_inventory'].includes(method)) return 'warehouse';
    return null;
  }
  function requestedCount(args) {
    const start = args.start_ridge ?? args.start ?? args.ridge_id;
    const end = args.end_ridge ?? args.end ?? args.ridge_id;
    return Number.isInteger(start) && Number.isInteger(end) && end >= start ? end-start+1 : null;
  }
  function routeThrough(origin, ridges, ridgeCount) {
    // Sampling a few passes keeps a whole-field action legible; every confirmed ridge is shaded separately.
    const sample = ridges.length <= 3 ? ridges : [ridges[0],ridges[Math.floor(ridges.length/2)],ridges.at(-1)];
    let edge = origin[0] < .5 ? .025 : .975;
    const points = [origin,[edge,origin[1]]];
    for (const ridge of sample) {
      const z = (ridge+.5)/ridgeCount;
      points.push([edge,z]);
      edge = 1-edge;
      points.push([edge,z]);
    }
    return points;
  }
  function build(calls, ridgeCount) {
    let positions = {};
    const actions = [{positions,actor:null,ridges:[],route:[],duration:800}];
    for (const call of calls) {
      const [app,method] = call.tool.split('__');
      const actor = asset(app, method), out = call.output ?? {};
      const failed = Boolean(call.error) || ['error','failed'].includes(out.status);
      const full = !failed && app==='TractorApp' && wholeField.has(method);
      const confirmed = full ? Array.from({length:ridgeCount},(_,i)=>i) : out[work[method]];
      // Some partial returns explicitly identify completed work even when the call also has an error.
      const ridges = Array.isArray(confirmed) ? [...new Set(confirmed.filter(i=>Number.isInteger(i)&&i>=0&&i<ridgeCount))] : [];
      const path = mobile[app] && ridges.length ? routeThrough(positions[actor]?.point ?? homes[actor],ridges,ridgeCount) : [];
      const action = {actor,failed,full,positions,ridges,route:path,requested:requestedCount(call.input ?? {}),
        sensorIds:app==='SensorApp' ? (out[(actor||'')+'_sensors'] ?? [out]).map(s=>s.sensor_id).filter(id=>id!=null) : [],
        duration:path.length ? 1900 + Math.min(ridges.length,3)*240 : 850};
      actions.push(action);
      if (path.length) positions = {...positions,[actor]:poseAt(path,1)};
    }
    return actions;
  }
  function poseAt(path,t) {
    // The aspect ratio is about 2:1 in both field renderers.
    const lengths = path.slice(1).map(([x,z],i)=>Math.hypot((x-path[i][0])*2,z-path[i][1]));
    let distance = Math.max(0,Math.min(1,t))*lengths.reduce((a,b)=>a+b,0);
    for(let i=0;i<lengths.length;i++) {
      if(distance<=lengths[i] || i===lengths.length-1){
        const [x,z]=path[i],dx=path[i+1][0]-x,dz=path[i+1][1]-z;
        const f=lengths[i] ? Math.min(1,distance/lengths[i]) : 0;
        return {point:[x+dx*f,z+dz*f],angle:Math.atan2(dz,dx*2)};
      }
      distance-=lengths[i];
    }
  }
  function snapshot(action,t) {
    const positions = action.route.length ? {...action.positions,[action.actor]:poseAt(action.route,t)} : action.positions;
    return {action,positions,t};
  }
  function caption(action) {
    if (action.full) return 'Whole field';
    if (!action.ridges.length) return '';
    const n=action.ridges.length;
    return (action.requested>n ? n+' of '+action.requested : n)+' '+(n===1 && !(action.requested>1)?'ridge':'ridges')+' covered';
  }
  return {build,snapshot,caption};
})();
