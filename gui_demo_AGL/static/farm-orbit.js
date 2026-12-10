import * as THREE from './vendor/three.module.js';

// The world is in illustration units. Ridge IDs and growth observations come from the replay.
const field = { length: 23, width: 11.4, centerZ: 1.7 };
const limits = THREE.MathUtils.clamp;
const home = { azimuth: -.45, elevation: .72, zoom: 1 };
export function createFarmOrbit(canvas, pose, devices, ridgeCount, onPick) {
  const renderer = new THREE.WebGLRenderer({canvas, antialias:true, alpha:false});
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xeaf0ec);
  const camera = new THREE.OrthographicCamera(-18,18,12,-12,.1,160);
  const hemi = new THREE.HemisphereLight(0xfffbee,0xd4cfb5,2.05);
  const sun = new THREE.DirectionalLight(0xfff8df,2.0);
  sun.position.set(-12,24,3);
  scene.add(hemi,sun);
  const geometries = new Set(), materials = new Map();
  const geometry = g => {geometries.add(g); return g;};
  const box = geometry(new THREE.BoxGeometry());
  const cylinder = geometry(new THREE.CylinderGeometry(.5,.5,1,16));
  const leaf = geometry(new THREE.IcosahedronGeometry(.5,0));
  function material(hex) {
    if (!materials.has(hex)) materials.set(hex,new THREE.MeshStandardMaterial({color:hex,roughness:.95,flatShading:true}));
    return materials.get(hex);
  }
  function shape(parent, geo, color, x,y,z, sx,sy,sz) {
    const obj = new THREE.Mesh(geo,material(color));
    obj.position.set(x,y,z); obj.scale.set(sx,sy,sz); parent.add(obj);
    return obj;
  }
  function block(parent, color, x,y,z, sx,sy,sz) {return shape(parent,box,color,x,y,z,sx,sy,sz);}
  const grid = new THREE.GridHelper(160,80,0xc6d0c7,0xd4ded5);
  grid.position.y=-.4; scene.add(grid);
  const island=block(scene,0xbac09e,0,-.18,0,26.9,.36,17.7);
  block(scene,0xd1c2a0,0,.013,-5.75,26,.025,3.9);
  block(scene,0xdcd0b4,0,.032,-5.8,25.3,.012,3.2);
  block(scene,0xcdc09e,-12,.015,field.centerZ,.49,.03,12.45);
  block(scene,0xcdc09e,12,.015,field.centerZ,.49,.03,12.45);
  const substrate = block(scene,0x988869,0,.041,field.centerZ,field.length+.1,.074,field.width+.1);
  substrate.userData.field = true;
  const pitch = field.width / ridgeCount;
  const firstZ = field.centerZ - field.width/2;
  const ridgeAt = z => limits(Math.floor((z-firstZ)/pitch),0,ridgeCount-1);
  const dummy = new THREE.Object3D();
  const rows = new THREE.InstancedMesh(box,material(0xffffff),ridgeCount);
  scene.add(rows); rows.userData.ridges = true;
  const plantsPerRow=96;
  const plants = new THREE.InstancedMesh(leaf,material(0xffffff),ridgeCount*plantsPerRow);
  scene.add(plants); plants.userData.field=true;
  plants.count=0;
  for(let i=0;i<ridgeCount;i++) {
    dummy.position.set(0,.084,firstZ+(i+.5)*pitch);
    dummy.scale.set(field.length,.06,pitch*.90);
    dummy.updateMatrix(); rows.setMatrixAt(i,dummy.matrix);
  }
  const groups = new Map(), known = new Set(devices.map(pair=>pair[0]));
  function device(key,x,z) {
    const group=new THREE.Group();
    group.position.set(x,.045,z); group.userData.hit={key};
    groups.set(key,group); scene.add(group); return group;
  }
  if (known.has('warehouse')) {
    const g=device('warehouse',8.85,-6.4);
    block(g,0xd8d7c9,0,.61,0,4.28,1.22,2.3);
    // A continuous pitched roof meets both gable ends.
    const profile=new THREE.Shape();
    profile.moveTo(-1.21,0);profile.lineTo(1.21,0);profile.lineTo(0,.71);profile.closePath();
    const roof=geometry(new THREE.ExtrudeGeometry(profile,{depth:4.56,bevelEnabled:false}));
    const mesh=new THREE.Mesh(roof,material(0xa9b9ae));
    mesh.rotation.y=Math.PI/2; mesh.position.set(-2.28,1.21,0); g.add(mesh);
    block(g,0x78877f,-.34,.47,1.163,1.62,.94,.04);
    for(let i=1;i<=5;i++)block(g,0x9ba69d,-.34,i*.15,1.19,1.56,.016,.012);
    for(let i=0;i<13;i++)for(const side of [-1,1]){
      const seam=block(g,0x98aa9c,-2.12+i*.35,1.575,side*.60,.022,.025,1.39);
      seam.rotation.x=side*Math.atan2(.71,1.21);
    }
  }
  function wheel(group,x,y,z,r,width) {
    const outer=shape(group,cylinder,0x38433d,x,y,z,r*2,width,r*2);
    outer.rotation.x=Math.PI/2;
    const hub=shape(group,cylinder,0xb5ad84,x,y,z,r*.95,width+.015,r*.95);
    hub.rotation.x=Math.PI/2;
  }
  if(known.has('tractor')){
    const g=device('tractor',3.9,-5.9);
    for(const z of [-.43,.43]){
      wheel(g,-.48,.37,z,.37,.21);wheel(g,.60,.26,z,.26,.15);
    }
    block(g,0x6c814a,0,.49,0,1.76,.32,.66);
    block(g,0x8daba5,-.39,.9,0,.66,.55,.64);
    block(g,0x779247,-.42,1.21,0,.81,.10,.76);
    block(g,0x91a658,.43,.72,0,.78,.25,.60);
    block(g,0x4e5951,.49,.98,-.19,.08,.34,.08);
  }
  if(known.has('robot')){
    const g=device('robot',-5,-6.15);
    for(const z of [-.28,.28])block(g,0x424d44,0,.16,z,.88,.24,.19);
    block(g,0xcbcbb3,0,.34,0,.79,.26,.54);
    block(g,0x616e65,.19,.57,0,.06,.28,.06);
  }
  for(const [key,x,spread] of [['mavic',-3.3,.4],['matrice',-1.4,.5]]){
    if(!known.has(key))continue;
    const g=device(key,x,-6.2);
    block(g,key==='mavic'?0xb6bfb4:0x59695c,0,.23,0,.37,.19,.32);
    for(const sign of [-1,1]){
      const arm=block(g,0x67756b,0,.23,0,spread*2.65,.065,.065);
      arm.rotation.y=sign*Math.PI/4;
    }
    for(const dx of [-spread,spread])for(const dz of [-spread,spread]){
      shape(g,cylinder,0x5d695f,dx,.275,dz,.13,.12,.13);
      const prop=block(g,0x859184,dx,.34,dz,.48,.027,.095);
      prop.rotation.y=dx*2;
    }
  }
  const sensors=new THREE.Group();scene.add(sensors);
  const markers=new Map();
  const ringGeometry=geometry(new THREE.RingGeometry(.90,1,40));
  function activityRing(parent,radius) {
    const ring=new THREE.Mesh(ringGeometry,material(0x267984));
    ring.rotation.x=-Math.PI/2;ring.scale.setScalar(radius);ring.position.y=.20;
    ring.visible=false;parent.add(ring);return ring;
  }
  const activeRing=activityRing(scene,1);
  const coverageMaterial=new THREE.MeshBasicMaterial({color:0x55c6cc,transparent:true,opacity:.28,depthWrite:false});
  const coverage=new THREE.InstancedMesh(box,coverageMaterial,ridgeCount);
  coverage.count=0;scene.add(coverage);
  const yards=new Map([...groups].map(([key,g])=>[key,g.position.clone()]));
  function updateSensors(readings) {
    const visible=new Set();
    for(const [group,items] of Object.entries(readings))for(const s of Object.values(items)){
      const id=group+'/'+s.id; visible.add(id);
      let pin=markers.get(id);
      if(!pin){
        pin=new THREE.Group();pin.userData.hit={key:group,id:s.id};
        shape(pin,cylinder,0x657567,0,.32,0,.05,.55,.05);
        shape(pin,cylinder,0xe3e6d0,0,.60,0,.16,.09,.16);
        pin.userData.ring=activityRing(pin,.32);
        markers.set(id,pin); sensors.add(pin);
      }
      pin.position.set((group==='soil'?-1:1)*(field.length/2-.07),0,firstZ+(s.ridge+.5)*pitch);
    }
    for(const [id,pin] of markers)pin.visible=visible.has(id);
  }
  const color=new THREE.Color(), ray=new THREE.Raycaster(), pointerNdc=new THREE.Vector2();
  const target=new THREE.Vector3(0,.25,0),north=new THREE.Vector3();
  let frame=0, closed=false;
  let width=0,height=0,ratio=0;
  function draw() {
    frame=0;if(closed || !canvas.isConnected)return;
    const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;
    const nextRatio=Math.min(window.devicePixelRatio||1,2);
    if(w!==width||h!==height||ratio!==nextRatio){
      width=w;height=h;ratio=nextRatio;
      renderer.setDrawingBufferSize(w,h,ratio);
    }
    const a=pose.azimuth, e=pose.elevation;
    camera.position.set(50*Math.sin(a)*Math.cos(e),50*Math.sin(e),50*Math.cos(a)*Math.cos(e)).add(target);
    camera.lookAt(target);
    const halfWidth=(13.45*Math.abs(Math.cos(a))+8.85*Math.abs(Math.sin(a)))*1.13;
    const depth=13.45*Math.abs(Math.sin(a))+8.85*Math.abs(Math.cos(a));
    const halfHeight=Math.max(halfWidth*h/w,depth*Math.sin(e)*1.14+1.6);
    camera.top=halfHeight;camera.bottom=-halfHeight;camera.right=halfHeight*w/h;camera.left=-camera.right;
    camera.zoom=pose.zoom;camera.updateProjectionMatrix();
    renderer.render(scene,camera);
    north.copy(target);north.z-=1;north.project(camera);
    const needle=canvas.parentElement?.querySelector('.farm-north i');
    if(needle)needle.style.transform='rotate('+Math.atan2(north.x*w,north.y*h)+'rad)';
  }
  function schedule(){if(!closed&&!frame)frame=requestAnimationFrame(draw);}
  let shownAction=null;
  function drawActivity({action,positions,t}){
    if(action!==shownAction){
      shownAction=action;
      action.ridges.forEach((ridge,i)=>{
        dummy.rotation.set(0,0,0);
        dummy.position.set(0,.205,firstZ+(ridge+.5)*pitch);
        dummy.scale.set(field.length,.012,pitch*.97);
        dummy.updateMatrix();coverage.setMatrixAt(i,dummy.matrix);
      });
      coverage.count=action.ridges.length;
      coverage.instanceMatrix.needsUpdate=true;
      coverage.computeBoundingSphere();
      for(const pin of markers.values()){
        const {key,id}=pin.userData.hit;
        pin.userData.ring.visible=pin.visible && key===action.actor && action.sensorIds?.includes(id);
      }
    }
    for(const [key,group] of groups){
      const pose=positions[key];
      if(!pose){group.position.copy(yards.get(key));group.rotation.y=0;continue;}
      const [x,z]=pose.point;
      const airborne=(key==='mavic'||key==='matrice') && action.actor===key && action.route.length;
      group.position.set((x-.5)*field.length,airborne?.16+1.45*Math.sin(Math.PI*t):.16,firstZ+z*field.width);
      group.rotation.y=-pose.angle;
    }
    const targetGroup=groups.get(action.actor);
    activeRing.visible=Boolean(targetGroup);
    if(targetGroup){
      activeRing.material=material(action.failed?0xaa7046:0x267984);
      activeRing.position.set(targetGroup.position.x,.22,targetGroup.position.z);
      activeRing.scale.setScalar((action.actor==='warehouse'?2.62:1.14)*(1+.13*Math.sin(Math.PI*t)));
    }
    schedule();
  }
  const observer=new ResizeObserver(schedule);observer.observe(canvas);
  function update(state,stageColor) {
    let count=0;
    for(const [i,ridge] of state.ridges.entries()){
      const stage=stageColor(ridge);
      color.set(stage || (ridge.stage==='Unknown'?0xa6a795:0xa29269));
      rows.setColorAt(i,color);
      if(!stage||ridge.harvested)continue;
      for(let n=0;n<plantsPerRow;n++){
        const stripe=n%2, col=Math.floor(n/2);
        const jitter=Math.sin(i*37+col*19+stripe*7);
        dummy.position.set(-field.length/2+.20+(col+.5+stripe*.24)*(field.length-.5)/(plantsPerRow/2),
          .14,firstZ+(i+.28+stripe*.44)*pitch);
        dummy.scale.set(.26+.035*jitter,.125+.018*jitter,pitch*.42);
        dummy.rotation.y=jitter*.10;dummy.updateMatrix();plants.setMatrixAt(count,dummy.matrix);
        plants.setColorAt(count,color.clone().multiplyScalar(1.06+.10*jitter));count++;
      }
    }
    rows.instanceColor.needsUpdate=true;
    plants.count=count;plants.instanceMatrix.needsUpdate=true;
    if(plants.instanceColor)plants.instanceColor.needsUpdate=true;
    plants.computeBoundingSphere();
    updateSensors(state.sensors);
    schedule();
  }
  function hit(event) {
    const rect=canvas.getBoundingClientRect();
    pointerNdc.set((event.clientX-rect.left)/rect.width*2-1,1-(event.clientY-rect.top)/rect.height*2);
    ray.setFromCamera(pointerNdc,camera);
    // All ridge surfaces and devices participate in the same depth-ordered ray query.
    const objects=[...groups.values(),...Array.from(markers.values()).filter(m=>m.visible),rows,substrate,island];
    const nearest=ray.intersectObjects(objects,true)[0];
    if(!nearest)return null;
    if(nearest.object===rows)return {key:'crop',ridge:nearest.instanceId};
    if(nearest.object===substrate)return {key:'crop',ridge:ridgeAt(nearest.point.z)};
    for(let obj=nearest.object;obj;obj=obj.parent)if(obj.userData.hit)return obj.userData.hit;
    return null;
  }
  const events=new AbortController(), pointers=new Map();
  let moved=false, pinching=false;
  function on(type,handler,options={}){canvas.addEventListener(type,handler,{signal:events.signal,...options});}
  function zoomBy(factor){pose.zoom=limits(pose.zoom*factor,.65,5);schedule();}
  function reset(){Object.assign(pose,home);schedule();}
  function separation(){const [u,v]=pointers.values();return Math.hypot(u.x-v.x,u.y-v.y);}
  on('pointerdown',event=>{
    if(event.button!==0||pointers.size>=2)return;
    canvas.focus({preventScroll:true});
    canvas.setPointerCapture(event.pointerId);
    pointers.set(event.pointerId,{x:event.clientX,y:event.clientY,startX:event.clientX,startY:event.clientY});
    if(pointers.size===1){moved=false;pinching=false;}else{moved=true;pinching=true;}
    canvas.style.cursor='grabbing';
  });
  on('pointermove',event=>{
    const p=pointers.get(event.pointerId);
    if(!p){if(!pointers.size)canvas.style.cursor=hit(event)?'pointer':'grab';return;}
    const dx=event.clientX-p.x,dy=event.clientY-p.y;
    const before=pointers.size===2?separation():0;
    p.x=event.clientX;p.y=event.clientY;
    if(before>0){zoomBy(separation()/before);return;}
    if(pinching)return;
    if(Math.hypot(p.x-p.startX,p.y-p.startY)>4)moved=true;
    if(moved){
      pose.azimuth-=dx*.005;
      pose.elevation=limits(pose.elevation+dy*.004,.25,1.32);
      schedule();
    }
  });
  function finish(event,activate) {
    if(!pointers.delete(event.pointerId))return;
    if(!pointers.size)canvas.style.cursor='grab';
    if(activate&&!moved&&!pinching)onPick(hit(event));
  }
  on('pointerup',e=>finish(e,true));on('pointercancel',e=>finish(e,false));on('lostpointercapture',e=>finish(e,false));
  on('wheel',e=>{
    e.preventDefault();
    const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1);
    zoomBy(Math.exp(-limits(delta,-500,500)*(e.ctrlKey?.009:.001)));
  },{passive:false});
  on('keydown',e=>{
    switch(e.key){
      case 'ArrowLeft':pose.azimuth+=.10;break;
      case 'ArrowRight':pose.azimuth-=.10;break;
      case 'ArrowUp':pose.elevation=limits(pose.elevation+.08,.25,1.32);break;
      case 'ArrowDown':pose.elevation=limits(pose.elevation-.08,.25,1.32);break;
      case '+':case '=':zoomBy(1.15);break;
      case '-':zoomBy(1/1.15);break;
      case 'Home':case 'r':case 'R':reset();break;
      default:return;
    }
    e.preventDefault();schedule();
  });
  return {canvas,update,drawActivity,zoomBy,reset,dispose(){
    closed=true;events.abort();observer.disconnect();cancelAnimationFrame(frame);
    rows.dispose();plants.dispose();coverage.dispose();coverageMaterial.dispose();grid.material.dispose();grid.geometry.dispose();
    geometries.forEach(g=>g.dispose()); materials.forEach(m=>m.dispose());
    renderer.dispose();renderer.forceContextLoss();
  }};
}
