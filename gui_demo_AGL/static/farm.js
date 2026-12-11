(() => {
  const farm = { step: 0, ridge: 0, view: '', selection: null, zoom: 1 };
  const orbitPose = {azimuth:-.45,elevation:.72,zoom:1};
  let observer, timer, orbit, motionFrame, actions, stepOptions;
  let progress=1, originTime=null, paintMotion=null, continuePlayback=false, continueAction=false;
  function elapsed() {
    return originTime===null ? progress : Math.min(1,(performance.now()-originTime)/actions[farm.step].duration);
  }
  function freeze() {
    progress=elapsed();originTime=null;
    cancelAnimationFrame(motionFrame);
  }
  function startMotion(from=0) {
    progress=from;
    originTime=performance.now()-from*actions[farm.step].duration;
  }
  function paint() {
    cancelAnimationFrame(motionFrame);
    const time=elapsed();
    const action=actions[farm.step];
    const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    paintMotion?.(window.FarmMotion.snapshot(action,reduced?1:time));
    if(action.actor && time<1 && originTime!==null && !reduced)motionFrame=requestAnimationFrame(paint);
  }
  function clearView(){
    stop();
    freeze();paintMotion=null;
    observer?.disconnect(); observer=null;
    orbit?.dispose(); orbit=null;
  }
  window.disposeFarmView=clearView;

  let run, data, archive, devices, sensorId;
  const html = value => String(value ?? '—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const paths = {
    plot:'M3 8l9-5 9 5-9 5z M3 12l9 5 9-5 M3 16l9 5 9-5', clock:'M12 3a9 9 0 1 0 .01 0 M12 7v5l3 2',
    cube:'m3 7 9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10',
    flat:'M3 5h18v14H3z M7 5v14 M12 5v14 M17 5v14', arrow:'m9 6 6 6-6 6',
    prev:'m15 6-6 6 6 6', play:'m8 5 11 7-11 7z', pause:'M8 5v14 M16 5v14',
    plus:'M12 5v14 M5 12h14', minus:'M5 12h14', reset:'M19 9a7.5 7.5 0 1 0 .2 6 M19 4v5h-5',
    close:'m6 6 12 12 M18 6 6 18', link:'M7 17 17 7 M8 7h9v9',
    tractor:'M2 16a4 4 0 1 0 8 0 4 4 0 1 0-8 0 M15 18a3 3 0 1 0 6 0 3 3 0 1 0-6 0 M5 12V5h7l2 8 6 1 M4 5h9 M10 17h5',
    robot:'M4 11h16v7H4z M7 18v2m10-2v2 M9 11V7h6v4 M12 7V4 M7 14h2 M15 14h2',
    mavic:'m6 6 12 12 M18 6 6 18 M7 5a3 2 0 1 1-6 0 3 2 0 1 1 6 0 M23 5a3 2 0 1 1-6 0 3 2 0 1 1 6 0 M7 19a3 2 0 1 1-6 0 3 2 0 1 1 6 0 M23 19a3 2 0 1 1-6 0 3 2 0 1 1 6 0',
    warehouse:'M2 10 12 4l10 6 M4 9v11h16V9 M8 20v-7h8v7 M8 16h8',
    soil:'M12 21V12 M9 17h6 M5 6a9 9 0 0 1 14 0 M8 9a5 5 0 0 1 8 0 M11 12a1 1 0 1 1 2 0',
    canopy:'M12 21v-8 M5 11c0-4-2-6-2-6 6-1 10 2 9 8-4 1-6 0-7-2z M13 13c0-5 3-8 8-8 0 5-2 8-8 8z'
  };
  function icon(name, size=16) {
    return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name==='matrice'?'mavic':name]+'"/></svg>';
  }
  function button(name, action, content, cls='') {
    return '<button type="button" class="'+cls+'" data-farm-action="'+action+'" aria-label="'+name+'" title="'+name+'">'+content+'</button>';
  }
  function stateAt(step, field = data) {
    const events = field.archive;
    const empty = () => ({stage:'Unknown',planted:false,harvested:false,cycle:'initial'});
    const state = {ridges:Array.from({length:field.ridge_count},empty),width:null,devices:{},sensors:{}};
    for (let i=0;i<=step;i++) {
      const e=events[i];
      if (i && events[i-1].time.slice(0,10)!==e.time.slice(0,10)) {
        for (const r of state.ridges) if(r.planted && !r.harvested) r.stage='Unknown';
      }
      if(e.width!=null) {
        state.width=e.width;
        state.ridges=state.ridges.map(()=>({...empty(),stage:'Bare'}));
      }
      if(e.load) state.seed=e.load;
      for(const rid of e.plant || []) {
        if(state.ridges[rid]) Object.assign(state.ridges[rid],{planted:true,harvested:false,
          stage:'Planted',seed:state.seed,spacing:e.spacing,depth:e.depth,cycle:e.cycle});
      }
      for(const rid of e.harvest || []) {
        if(state.ridges[rid]) Object.assign(state.ridges[rid],{harvested:true,stage:'Harvested'});
      }
      for(const [rid,stage,planted,harvested,cultivar,spacing] of e.observe || []) {
        const r=state.ridges[rid];
        if (!r) continue;
        if (stage!=null) r.stage=String(stage);
        if (planted!=null) r.planted=planted;
        if (harvested!=null) r.harvested=harvested;
        if (cultivar!=null) r.seed=cultivar;
        if (spacing!=null) r.spacing=spacing;
      }
      for(const [key,values] of Object.entries(e.reading || {})) state.devices[key]={values,step:e.step};
      for(const [key,items] of Object.entries(e.sensors || {})) {
        state.sensors[key] ||= {};
        for(const item of items) state.sensors[key][item.id]={...item,step:e.step};
      }
    }
    return state;
  }
  function dateLabel(time) {
    const date=new Date(String(time || '').replace(' ','T'));
    if (Number.isNaN(date.getTime())) return 'Time unavailable';
    return date.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})+
      ' · '+date.toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});
  }
  const stages={VE:'Emergence',VC:'Cotyledon',R1:'Beginning bloom',R2:'Full bloom',
    R3:'Beginning pod',R4:'Full pod',R5:'Beginning seed',R6:'Full seed',R7:'Beginning maturity',R8:'Full maturity',
    PLANTED_PRE_EMERGENCE:'Pre-emergence',NOT_PLANTED:'Unplanted',BARE:'Bare'};
  function stageName(r) {
    if(r.harvested) return 'Harvested';
    if(!r.planted && r.stage!=='Unknown') return 'Unplanted';
    const key=r.stage.toUpperCase();
    if (/^[VR][0-9EC]+$/.test(key) && stages[key]) return key+' · '+stages[key];
    return stages[key] || r.stage;
  }
  function stageColor(r) {
    if(r.harvested) return '#b2a07a';
    const palette={VE:'#adbc82',VC:'#a2b878',V1:'#9eb66f',V2:'#92af67',V3:'#86a55d',V4:'#7e9f57',
      R1:'#67985f',R2:'#609265',R3:'#5b8b57',R4:'#628d51',R5:'#779650',R6:'#85994d',R7:'#b3aa61',R8:'#bc995f'};
    return r.planted ? palette[r.stage] || (/^V[0-9]+$/.test(r.stage)?'#739556':null) : null;
  }
  function shade(color, adjustment) {
    const channels=[1,3,5].map(i=>Math.max(0,Math.min(255,parseInt(color.slice(i,i+2),16)+adjustment)));
    return 'rgb('+channels.join(',')+')';
  }
  const yard = {tractor:[15.6,-1.48],robot:[6.8,-1.75],mavic:[8.4,-1.9],matrice:[10.4,-1.95],warehouse:[20.4,-2.15],soil:[.35,2.72],canopy:[22.8,2.72]};
  function seeded(v) { const n=Math.sin(v*78.233+1.31)*43758.5453;return n-Math.floor(n); }
  function renderOverview(canvas,state) {
    if(!canvas.isConnected) return;
    const rect=canvas.getBoundingClientRect(), w=rect.width, h=rect.height;
    if(!w || !h) return;
    const dpi=Math.min(devicePixelRatio||1,2); canvas.width=Math.round(w*dpi);canvas.height=Math.round(h*dpi);
    const ctx=canvas.getContext('2d');ctx.scale(dpi,dpi);
    let coord={...yard};
    const top=true, a=1,b=0;
    const slope=top?1:.59, elev=top?0:.94;
    const project=(x,y,z=0)=>[x*a-y*b,(x*b+y*a)*slope-z*elev];
    const site=[[-1.65,-4.4],[25.3,-4.4],[25.3,13.35],[-1.65,13.35]];
    const corners=site.map(p=>project(...p));
    const xs=corners.map(p=>p[0]),ys=corners.map(p=>p[1]);
    const minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
    const scale=Math.min(w*.89/(maxX-minX),h*(top?.70:.67)/(maxY-minY))*farm.zoom;
    const tx=w*.5-scale*(minX+maxX)/2,ty=h*(top?.52:.54)-scale*(minY+maxY)/2;
    function p(x,y,z=0){const q=project(x,y,z);return [tx+q[0]*scale,ty+q[1]*scale];}
    function screenPoly(points,fill,stroke='',width=1){
      ctx.beginPath();points.forEach((q,i)=>{if(i) ctx.lineTo(q[0],q[1]);else ctx.moveTo(q[0],q[1]);});ctx.closePath();
      if(fill){ctx.fillStyle=fill;ctx.fill();} if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke();}
    }
    const poly=(points,fill,stroke,width)=>screenPoly(points.map(q=>p(...q)),fill,stroke,width);
    function line(a,b,color,width){const q=p(...a),r=p(...b);ctx.beginPath();ctx.moveTo(...q);ctx.lineTo(...r);ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();}
    function surf(x1,y1,x2,y2,z,color){poly([[x1,y1,z],[x2,y1,z],[x2,y2,z],[x1,y2,z]],color);}
    function disk(x,y,z,rx,ry,fill,rot=0){const [u,v]=p(x,y,z);ctx.beginPath();ctx.ellipse(u,v,Math.max(.3,rx*scale),Math.max(.23,ry*scale),rot,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();}
    // The site is deliberately diagrammatic. Only recorded stages change crop colour.
    const bg=ctx.createLinearGradient(0,0,0,h);bg.addColorStop(0,'#eaf0ed');bg.addColorStop(.6,'#f2f4f0');bg.addColorStop(1,'#e9eee8');ctx.fillStyle=bg;ctx.fillRect(0,0,w,h);
    ctx.save();
    for(let x=-50;x<80;x+=2.35) line([x,-65],[x,75],'rgba(105,127,116,.078)',.7);
    for(let y=-60;y<84;y+=2.35) line([-64,y],[80,y],'rgba(105,127,116,.078)',.7);
    ctx.restore();
    ctx.save();ctx.shadowColor='rgba(44,60,36,.28)';ctx.shadowBlur=scale*.95;ctx.shadowOffsetY=scale*.58;poly(site,'#bac5a5');ctx.restore();
    const rim=top?0:.35;
    for(let i=0;i<4;i++){const c=site[i],d=site[(i+1)%4];poly([[...c,0],[...d,0],[...d,-rim],[...c,-rim]],['#aea68e','#9c957e','#817b66','#9c967c'][i]);}
    poly(site,'#b9c1a2');
    // Desaturated grassy margins with seeded texture and a pale service track.
    for(let i=0;i<2800;i++){
      const x=-1.64+seeded(i+.1)*26.92,y=-4.39+seeded(i+.6)*17.73;
      disk(x,y,.001,.024+.026*seeded(i+5),.015,i%3===0?'#d2d5b7':'#9ea98c');
    }
    surf(-1.2,-3.67,24.85,.63,.01,'#ccbf9f');
    surf(-.44,-3.32,24.5,-.04,.012,'#d7ccb0');
    surf(-.68,.3,-.17,12.57,.012,'#d1c3a5');
    surf(23.6,.3,24.15,12.57,.012,'#d1c3a5');
    for(let i=0;i<570;i++){const x=seeded(i+204.5)*25-1,y=seeded(i+913.3)*3.4-3.4;disk(x,y,.016,.018,.012,'#bbae91');}
    const xmin=.27,xmax=23.30,ymin=1.04,ymax=12.40,dy=(ymax-ymin)/state.ridges.length;
    surf(xmin-.16,ymin-.15,xmax+.13,ymax+.13,.016,'#a29571');
    surf(xmin,ymin,xmax,ymax,.018,'#756a4a');
    function prism(x,y,z,sx,sy,sz,cols){
      const verts=[[x,y],[x+sx,y],[x+sx,y+sy],[x,y+sy]];
      const faces=verts.map((v,i)=>[v,verts[(i+1)%4],i]).sort((u,v)=>
        (u[0][0]+u[1][0]-v[0][0]-v[1][0])*b+(u[0][1]+u[1][1]-v[0][1]-v[1][1])*a);
      faces.forEach(([v,w,i])=>poly([[...v,z],[...w,z],[...w,z+sz],[...v,z+sz]],cols[1+i%2]));
      poly(verts.map(v=>[...v,z+sz]),cols[0]);
    }
    function warehouse(){
      const x=18.5,y=-3.3,l=4.3,d=2.4,ht=.97,mid=y+d/2;
      disk(x+2.6,y+1.6,.02,2.7,1,'rgba(75,72,56,.18)',top?0:-.35);
      prism(x,y,.035,l,d,ht,['#e8e4d6','#cbc9b9','#aeb3a6']);
      for(const end of [x,x+l]) poly([[end,y,ht],[end,y+d,ht],[end,mid,ht+.72]],'#d0d1c3');
      for(const side of [y-.12,y+d+.12]) {
        poly([[x-.14,side,ht],[x+l+.14,side,ht],[x+l+.14,mid,ht+.76],[x-.14,mid,ht+.76]],side<mid?'#9aa9a3':'#b7c2b8');
        for(let i=0;i<15;i++){
          const xx=x+i*(l/14);line([xx,side,ht+.012],[xx,mid,ht+.77],side<mid?'#85978f':'#a0b1a5',.85);
        }
      }
      line([x-.14,mid,ht+.77],[x+l+.14,mid,ht+.77],'#e2e4d7',1.7);
      poly([[x+1,y+d+.014,.035],[x+2.65,y+d+.014,.035],[x+2.65,y+d+.014,.85],[x+1,y+d+.014,.85]],'#788880');
      for(let t=.2;t<.85;t+=.17) line([x+1,y+d+.016,t],[x+2.65,y+d+.016,t],'#8f9b91',.65);
    }
    function tractor(){
      const [x,y]=coord.tractor;
      disk(x+.2,y+.15,.02,1.3,.5,'rgba(56,58,44,.22)');
      // Rear and front tires, cab glazing, green engine cowling.
      for(const off of [-.39,.39]) {
        disk(x-.46,y+off,.29,.34,top?.15:.35,'#38413d');disk(x+.56,y+off,.22,.24,top?.12:.245,'#3c4440');
        if(!top){disk(x-.45,y+off+.02,.29,.15,.17,'#b8af86');disk(x+.57,y+off+.02,.22,.10,.12,'#b8af86');}
      }
      prism(x-.77,y-.3,.35,1.51,.62,.27,['#91a555','#566f44','#657f46']);
      prism(x-.48,y-.28,.62,.59,.57,.51,['#bad0ca','#8ea6a1','#728b88']);
      prism(x-.56,y-.34,1.13,.74,.69,.08,['#829557','#5a7145','#84925a']);
      prism(x+.01,y-.28,.6,.71,.55,.22,['#99ad63','#708846','#708849']);
      line([x+.3,y-.18,.81],[x+.3,y-.18,1.11],'#505852',1.5);
    }
    function robot(){
      const [x,y]=coord.robot;disk(x+.1,y+.06,.02,.61,.29,'rgba(54,60,52,.2)');
      prism(x-.4,y-.30,.08,.8,.6,.21,['#515d58','#353c37','#3b463e']);
      prism(x-.34,y-.23,.27,.7,.48,.2,['#d7d5bf','#a8ae9a','#a8ae9a']);
      line([x+.17,y,.43],[x+.17,y,.8],'#626e61',1.65);
    }
    function drone(key,big){
      const [x,y]=coord[key], length=big?.41:.32, color=big?'#45534e':'#727f76';
      disk(x+.1,y+.05,.02,.60,.26,'rgba(58,63,54,.22)');
      for(const dx of [-length,length]) for(const dy of [-length*.8,length*.8]){
        line([x,y,.2],[x+dx,y+dy,.28],color,1.9);disk(x+dx,y+dy,.29,.23,.065,'#69756e',-.25);
      }
      prism(x-.17,y-.19,.17,.34,.4,.15,[big?'#67736b':'#b9c1b3','#505d54','#737d71']);
    }
    // Back row of the equipment yard, then the recorded field strips.
    const equipmentIds=new Set(devices.map(([id])=>id));
    if(equipmentIds.has('warehouse')) warehouse();
    for(let id=0;id<state.ridges.length;id++){
      const y=ymin+id*dy,r=state.ridges[id],color=stageColor(r);
      const green=!r.harvested && color;
      const soil=r.stage==='Unknown'?'#a6a795':r.planted?'#a29269':'#a59472';
      surf(xmin+.01,y+.015,xmax-.01,y+dy*.90,.028,color || soil);
      for(const offset of [.26,.72]){
        const cy=y+dy*offset,z=green?.095:.036;
        line([xmin,cy,z],[xmax,cy,z],green?shade(green,18):'#bdad87',Math.max(.38,scale*(top?.043:.038)));
        line([xmin,cy+.033,z-.02],[xmax,cy+.033,z-.02],green?shade(green,-23):'#837652',Math.max(.26,scale*.022));
        if(green) {
          ctx.fillStyle=shade(green,id%2?35:28);ctx.beginPath();
          for(let j=0;j<59;j++) {
            const q=p(xmin+.10+(j+seeded(id*79+j+offset)*.5)*(xmax-xmin-.23)/59,cy,z+.012+seeded(id*33+j)*.06);
            ctx.moveTo(q[0],q[1]);ctx.lineTo(q[0]+scale*.065,q[1]-.032*scale);ctx.lineTo(q[0]+.10*scale,q[1]+.003*scale);ctx.closePath();
          }
          ctx.fill();
        }
      }
    }
    // Sensor ridge positions are recorded. Longitudinal positions are illustrative.
    const sensorHits=[];
    for (const [group,items] of Object.entries(state.sensors)) {
      for (const item of Object.values(items)) {
        const x=group==='soil'?xmin+.05:xmax-.05,y=ymin+(item.ridge+.5)*dy;
        line([x,y,.07],[x,y,.38],'#5f7066',1.08);disk(x,y,.4,.063,.052,'#d7e0c9');
        sensorHits.push({group,id:item.id,screen:p(x,y,.4)});
      }
    }
    // Discrete markers identify yard entities only on hover or selection.
    canvas.farmHit=(clientX,clientY)=>{
      const u=clientX-rect.left,v=clientY-rect.top;
      const sensor=sensorHits.find(s=>Math.hypot(s.screen[0]-u,s.screen[1]-v)<7);
      const pts=Object.entries(coord).filter(([key])=>equipmentIds.has(key) && !['soil','canopy'].includes(key)).map(([key,[x,y]])=>[key,p(x,y,top?0:key==='warehouse'?.6:.22)]);
      let near=null,dist=Infinity;
      for(const [key,q] of pts){const d=Math.hypot(q[0]-u,q[1]-v);if(d<dist){dist=d;near=key;}}
      if(dist<Math.max(12,scale*.90))return {key:near};
      if(sensor) return {key:sensor.group,id:sensor.id};
      const xx=(u-tx)/scale,yy=(v-ty)/scale/slope;
      const wx=xx*a+yy*b,wy=-xx*b+yy*a;
      if(wx>=xmin && wx<=xmax && wy>=ymin && wy<=ymax) return {key:'crop',ridge:Math.min(state.ridges.length-1,Math.floor((wy-ymin)/dy))};
      return null;
    };
    function mapLabel(text,anchor,offsetX,offsetY,align='center') {
      const x=anchor[0]+offsetX,y=anchor[1]+offsetY;
      ctx.font='500 10px -apple-system, BlinkMacSystemFont, sans-serif';
      ctx.textAlign=align;ctx.textBaseline='middle';
      const width=ctx.measureText(text).width,left=align==='center'?x-width/2:align==='right'?x-width:x;
      if(left<4 || left+width>w-4 || y<8 || y>h-7)return;
      ctx.beginPath();ctx.moveTo(anchor[0],anchor[1]);ctx.lineTo(x,y);ctx.strokeStyle='rgba(77,92,73,.55)';ctx.lineWidth=.8;ctx.stroke();
      ctx.fillStyle='rgba(244,247,239,.94)';ctx.fillRect(left-4,y-7,width+8,14);
      ctx.fillStyle='#51604d';ctx.fillText(text,x,y);
    }
    if (top && scale>12) {
      for (const id of new Set([0,Math.floor((state.ridges.length-1)/2),state.ridges.length-1])) {
        const origin=p(xmin,ymin+(id+.5)*dy);
        mapLabel('R'+id,origin,-13,0,'right');
      }
    } else if (!top && scale>12 && !farm.selection) {
      if(equipmentIds.has('warehouse')) mapLabel('Warehouse',p(20.5,-2.15,1.7),20,-24);
      if(equipmentIds.has('tractor')) mapLabel('Tractor',p(...coord.tractor,1.2),-12,-24);
      mapLabel('Ridge '+(state.ridges.length-1),p(xmin+.2,ymax-.5*dy,.12),-17,18,'right');
    }
    // Direction marker relates to the world axes as the view rotates.
    const dx=-b, dyNorth=-a*slope, mag=Math.hypot(dx,dyNorth);
    const north=document.querySelector('#panel .farm-north i');
    if(north) north.style.transform='rotate('+Math.atan2(-dx/mag,-dyNorth/mag)+'rad)';
    // Keep the textured field in a backing canvas; only devices and work overlays change per frame.
    const background=document.createElement('canvas');
    background.width=canvas.width;background.height=canvas.height;
    background.getContext('2d').drawImage(canvas,0,0);
    function ring(point,radius,color) {
      ctx.beginPath();ctx.ellipse(...point,radius,radius*.70,0,0,Math.PI*2);
      ctx.strokeStyle=color;ctx.lineWidth=1.8;ctx.stroke();
    }
    paintMotion=({action,positions,t})=>{
      ctx.drawImage(background,0,0,w,h);
      coord={...yard};
      for(const [key,{point:[x,z]}] of Object.entries(positions))coord[key]=[xmin+x*(xmax-xmin),ymin+z*(ymax-ymin)];
      for(const id of action.ridges){
        const y=ymin+id*dy;
        surf(xmin,y,xmax,y+dy,0,'rgba(53,144,157,.21)');
        line([xmin,y+dy*.5],[xmin+.45,y+dy*.5],'#267984',1.4);
      }
      for(const [key,draw] of [['tractor',tractor],['robot',robot],['mavic',()=>drone('mavic',false)],['matrice',()=>drone('matrice',true)]]){
        if(!equipmentIds.has(key))continue;
        const [u,v]=p(...coord[key]);
        ctx.save();ctx.translate(u,v);ctx.rotate(positions[key]?.angle??0);ctx.translate(-u,-v);draw();ctx.restore();
      }
      if(farm.selection && coord[farm.selection] && !['soil','canopy'].includes(farm.selection))ring(p(...coord[farm.selection]),scale*1.16,'#416860');
      const active=action.failed?'#a16b42':'#267984', wave=1+.13*Math.sin(Math.PI*t);
      if(action.actor && ['soil','canopy'].includes(action.actor)){
        for(const s of sensorHits)if(s.group===action.actor && action.sensorIds.includes(s.id))ring(s.screen,5*wave,active);
      }else if(action.actor && coord[action.actor])ring(p(...coord[action.actor]),Math.max(8,scale*(action.actor==='warehouse'?2.55:1.14))*wave,active);
      if(scale>12)for(const [key,dx,dy] of [['robot',-12,-25],['mavic',1,25],['matrice',8,-25],['tractor',0,27],['warehouse',0,-scale*1.8]]){
        if(equipmentIds.has(key))mapLabel(devices.find(d=>d[0]===key)[1],p(...coord[key]),dx,dy);
      }
    };
    paint();
  }
  function stageImage(r) {
    if (data.crop !== 'Soybean' || !r.planted || r.harvested) return '';
    let name;
    if (['VE','VC','V1'].includes(r.stage)) name='seedling';
    else if (/^V[0-9]+$/.test(r.stage)) name='vegetative';
    else if (['R1','R2'].includes(r.stage)) name='flowering';
    else if (/^R[3-6]$/.test(r.stage)) name=r.stage.toLowerCase();
    else if (['R7','R8'].includes(r.stage)) name='mature';
    if (!name) return '';
    const ext=/^r[3-6]$/.test(name)?'.svg':'.png';
    return '<img class="farm-stage-image" src="/assets/crop-stages/soybean-'+name+ext+'" alt="Soybean '+html(stageName(r))+' illustration"><div class="farm-illustration-caption">Soybean stage illustration</div>';
  }
  function setSelection(key,ridge,id){
    farm.selection=key;if(ridge!=null)farm.ridge=ridge;
    sensorId=id;
    renderFarm();
    document.querySelector('.farm-popup button')?.focus({preventScroll:true});
  }
  const fieldNumbers = [1, 2].map(digits => new Intl.NumberFormat('en-GB', {
    minimumFractionDigits: digits, maximumFractionDigits: 6, useGrouping: false
  }));
  function fieldNumber(value, digits, unit) {
    return Number.isFinite(value) ? fieldNumbers[digits - 1].format(value) + unit : '—';
  }
  function fieldDelta(value, reference, digits, unit) {
    if (!Number.isFinite(value) || !Number.isFinite(reference)) return '—';
    const delta = Number((value - reference).toFixed(6));
    return (delta < 0 ? '−' : delta > 0 ? '+' : '') + fieldNumber(Math.abs(delta), digits, unit);
  }
  function changeTag(text, direction, explanation) {
    return '<span class="farm-delta ' + (direction > 0 ? 'is-up' : 'is-down') +
      '" title="' + html(explanation) + '" aria-label="' + html('Δ Original ' + text + '. ' + explanation) + '">' +
      'Δ Original <span class="farm-delta-value">' + html(text) + '</span></span>';
  }
  function seasonValue(metrics, key) {
    const value = metrics?.[key];
    if (!Number.isFinite(value)) return null;
    return key === 'recovered_yield_loss(%)' ? 100 - value : value;
  }
  function seasonChange(value, original) {
    if (value === null || original === null || value === original) return '';
    const difference = value - original;
    const relative = original !== 0;
    const change = relative ? difference / original * 100 : difference;
    const magnitude = Math.abs(change).toFixed(2);
    const text = (change > 0 ? '+' : '−') + (magnitude === '0.00' ? '<0.01' : magnitude) +
      (relative ? '%' : ' pp');
    const explanation = relative
      ? 'Relative change vs Original (' + original.toFixed(2) + '%).'
      : 'Change vs Original in percentage points because Original is 0.00%.';
    return changeTag(text, change, explanation);
  }
  function seasonResult() {
    const atEnd = archive.length > 1 && farm.step === archive.length - 1;
    const heading = '<h3>Season result</h3>';
    if (!atEnd) return heading + '<p>Available at the final step</p>';
    if (run.status !== 'completed' && run.terminal_verified !== true) {
      return heading + '<p>No completed season result</p>';
    }
    return heading + [
      ['Yield preserved', 'yield-preserved', 'recovered_yield_loss(%)',
        'Recovered yield as a percentage of the Oracle’s recovered yield. It can exceed 100%.'],
      ['KTC', 'ktc', 'ktc(%)', '']
    ].map(([label, id, key, hint]) => {
      const value = seasonValue(run.metrics, key), original = seasonValue(run.base_metrics, key);
      const description = hint ? ' title="' + html(hint) + '"' : '';
      return '<div class="farm-season-score" data-score="' + id + '"><span class="farm-score-label"' +
        description + '>' + label + '</span><span class="farm-reading"><b>' +
        (value === null ? '—' : value.toFixed(2) + '%') + '</b>' + seasonChange(value, original) +
        '</span></div>';
    }).join('');
  }
  function metricPanel(state) {
    const r = state.ridges[farm.ridge], history = data.oracle.ridges[farm.ridge] || {};
    const expected = history[r.cycle] || history.initial || {};
    const baseField = run.original_farm;
    const originalStep = baseField?.archive.findIndex(event => event.step === archive[farm.step].step);
    const original = originalStep >= 0 ? stateAt(originalStep, baseField) : null;
    const baseRidge = original?.ridges[farm.ridge];
    const metrics = [
      {name:'Crop', key:'crop', value:data.crop, base:baseField?.crop},
      {name:'Cultivar', key:'cultivar', value:r.seed, base:baseRidge?.seed},
      {name:'Seed spacing', key:'spacing', value:r.spacing, base:baseRidge?.spacing, oracle:expected.spacing, digits:1, unit:' cm'},
      {name:'Sowing depth', key:'depth', value:r.depth, base:baseRidge?.depth, oracle:expected.depth, digits:1, unit:' cm'},
      {name:'Ridge width', key:'width', value:state.width, base:original?.width, oracle:data.oracle.width, digits:2, unit:' m'}
    ];
    const rows = metrics.map(({name, key, value, base, oracle, digits, unit}) => {
      const formatted = digits ? fieldNumber(value, digits, unit) : value || '—';
      const before = digits ? fieldNumber(base, digits, unit) : base || '—';
      const changed = original && formatted !== before;
      const numericChange = Number.isFinite(value) && Number.isFinite(base);
      const change = changed && numericChange ? changeTag(fieldDelta(value, base, digits, unit), value - base,
        'Change in ' + name.toLowerCase() + ' vs Original (' + before + ').') : '';
      const baseline = changed ? '<small>Original ' + html(before) + '</small>' : '';
      const oracleDiff = digits ? '<small>Δ Oracle ' + fieldDelta(value, oracle, digits, unit) + '</small>' : '';
      return '<button class="farm-metric' + (changed ? ' is-changed' : '') + '" data-farm-action="library-' +
        key + '" aria-label="' + name + ' in Agronomic Knowledge Library" aria-describedby="field-reading-' + key +
        '"><span class="farm-k">' + name + icon('link', 13) + '</span><span class="farm-reading" id="field-reading-' +
        key + '"><b>' + html(formatted) + '</b>' + change + '</span>' + baseline + oracleDiff + '</button>';
    }).join('');
    const options = state.ridges.map((_, i) => '<option' + (i === farm.ridge ? ' selected' : '') + '>' + i + '</option>').join('');
    return '<aside class="farm-inspector farm-field-inspector"><section class="farm-results">' +
      seasonResult() + '</section><div class="farm-ridge-bar"><label>Ridge <select class="farm-ridge" aria-label="Selected ridge">' +
      options + '</select></label></div><div class="farm-params">' + rows + '</div></aside>';
  }
  function equipmentPanel(){
    return '<aside class="farm-inspector"><header><h3>Equipment</h3></header><div class="farm-equipment-list">'+devices.map(([key,label])=>
      button(label,'device-'+key,icon(key,19)+'<span>'+label+'</span>',farm.selection===key?'is-selected':'')).join('')+'</div></aside>';
  }
  function popup(state){
    const key=farm.selection;if(!key)return '';
    const r=state.ridges[farm.ridge], crop=key==='crop';
    const title=crop?'Ridge '+farm.ridge:devices.find(d=>d[0]===key)?.[1]||'';
    const group=state.sensors[key];
    const reading=group ? (group[sensorId] || Object.values(group)[0]) : state.devices[key];
    const selector=group && Object.keys(group).length>1?'<select aria-label="Choose sensor" class="farm-sensor">'+Object.keys(group).map(id=>'<option '+(id===reading.id?'selected':'')+'>'+html(id)+'</option>').join('')+'</select>':'';
    const fields=crop?[['Crop',data.crop],['Cultivar',r.seed||'—'],['Growth stage',stageName(r)]]:reading?.values||[];
    return '<section class="farm-popup" role="dialog" aria-label="'+title+'"><header><b>'+title+'</b>'+button('Close details','close',icon('close',15))+'</header>'+selector+(crop?stageImage(r):'')+
      (fields.length?'<dl>'+fields.map(([k,v])=>'<div><dt>'+html(k)+'</dt><dd>'+html(v)+'</dd></div>').join('')+'</dl>':'')+
      (reading&&!crop?'<small>Recorded at step '+reading.step+'</small>':'')+'</section>';
  }
  function stop(){clearTimeout(timer);timer=null;}
  function nextAfterAction(){
    stop();
    if(farm.step<archive.length-1){
      timer=setTimeout(()=>jump(farm.step+1,true),Math.max(100,(1-elapsed())*actions[farm.step].duration)+120);
    }
  }
  function jump(step,playing=false) {
    stop();
    farm.step=Math.max(0,Math.min(archive.length-1,step));
    if(!document.querySelector('#panel .farm-viewport')) {stop();return;}
    startMotion();
    if(playing)nextAfterAction();
    renderFarm();
  }
  function renderFarm(){
    const rail=document.getElementById('rail'),panel=document.getElementById('panel');
    const inspectorScroll = panel.querySelector('.farm-field-inspector')?.scrollTop || 0;
    const state=stateAt(farm.step),e=archive[farm.step],top=farm.view==='farm-2d';
    const action=actions[farm.step];
    cancelAnimationFrame(motionFrame);paintMotion=null;
    const plotName=data.crop==='Unknown'?'Field':html(data.crop)+' field';
    rail.innerHTML='<div class="farm-rail"><div class="farm-smallhead">FARM PLOTS</div><div class="farm-active-plot">'+icon('plot',23)+'<div><b>'+plotName+'</b><small>'+state.ridges.length+' ridges</small></div></div></div>';
    const r=state.ridges[farm.ridge];
    panel.innerHTML='<div class="farm-frame"><div class="farm-heading"><div><div class="farm-eyebrow">FARM PLOTS</div><h1>'+plotName+'</h1></div><div class="farm-modes">'+
      button('3D field','farm-3d',icon('cube')+'3D view',top?'':'active')+button('2D overview','farm-2d',icon('flat')+'2D overview',top?'active':'')+
      '</div></div><div class="farm-viewport"><div class="farm-scene"><canvas aria-label="Schematic '+(top?'two-dimensional':'three-dimensional')+' field with '+state.ridges.length+' ridges and equipment"></canvas>'+
      '<div class="farm-canvas-meta"><i></i>'+html(stageName(r))+'</div><div class="farm-north"><span>N</span><i></i></div>'+
      '<div class="farm-map-foot"><span>'+(top?'Illustrated layout':'Drag to rotate · Scroll to zoom')+'</span><div>'+button('Zoom out','minus',icon('minus',15))+button('Zoom in','plus',icon('plus',15))+button('Reset view','reset',icon('reset',15))+'</div></div>'+
      popup(state)+'</div>'+(top?equipmentPanel():metricPanel(state))+'</div>'+
      '<section class="farm-timeline"><div class="farm-tline-info"><div class="farm-tline-title">'+icon('clock')+'<b>Action timeline</b></div><span class="farm-time">'+dateLabel(e.time)+'</span></div>'+
      '<div class="farm-playbar">'+button('Previous action','prev',icon('prev',14))+button(timer?'Pause playback':'Play actions','play',icon(timer?'pause':'play',14))+button('Next action','next',icon('arrow',14))+
      '<input aria-label="Action timeline" type="range" min="0" max="'+(archive.length-1)+'" value="'+farm.step+'" style="--pos:'+(farm.step/Math.max(1,archive.length-1)*100)+'%"><span class="farm-counter">Step <b>'+e.step+'</b> / '+archive[archive.length-1].step+'</span></div>'+
      '<div class="farm-tool-name"><select aria-label="Tool call" class="farm-step-select">'+stepOptions+'</select>'+
      (action.actor||action.ridges.length?button('Replay this action','replay','Replay'):'')+
      (e.error?'<em>Tool error</em>':'')+'<span class="farm-coverage">'+window.FarmMotion.caption(action)+'</span></div></section></div>';
    const stepSelect=panel.querySelector('.farm-step-select');
    stepSelect.value=String(farm.step);
    function pauseControls() {
      if(!timer)return;
      stop();freeze();
      const play=panel.querySelector('[data-farm-action="play"]');
      play.innerHTML=icon('play',14);play.setAttribute('aria-label','Play actions');play.title='Play actions';
    }
    stepSelect.onpointerdown=stepSelect.onkeydown=pauseControls;
    stepSelect.onchange=()=>{jump(Number(stepSelect.value));panel.querySelector('.farm-step-select')?.focus({preventScroll:true});};
    const ridgeSelect=panel.querySelector('.farm-ridge'),sensorSelect=panel.querySelector('.farm-sensor');
    if (inspectorScroll && ridgeSelect) ridgeSelect.closest('.farm-field-inspector').scrollTop = inspectorScroll;
    if(ridgeSelect) ridgeSelect.onchange=()=>{farm.ridge=Number(ridgeSelect.value);renderFarm();};
    if(sensorSelect) sensorSelect.onchange=()=>{sensorId=sensorSelect.value;renderFarm();panel.querySelector('.farm-sensor')?.focus();};
    window.agl.farmStep=e.step;
    let canvas=panel.querySelector('canvas');
    observer?.disconnect();
    if(top){
      orbit?.dispose();orbit=null;
      observer=new ResizeObserver(()=>renderOverview(canvas,state));observer.observe(canvas);
      renderOverview(canvas,state);
    }else{
      if(orbit){
        canvas.replaceWith(orbit.canvas);canvas=orbit.canvas;
        orbit.update(state,stageColor);
        paintMotion=orbit.drawActivity;paint();
      }else{
        import('./farm-orbit.js').then(({createFarmOrbit})=>{
          if(!canvas.isConnected)return;
          orbit=createFarmOrbit(canvas,orbitPose,devices,data.ridge_count,hit=>{
            if(hit)setSelection(hit.key,hit.ridge,hit.id);
            else if(farm.selection)setSelection(null);
          });
          orbit.update(state,stageColor);
          paintMotion=orbit.drawActivity;paint();
        }).catch(()=>{
          if(!canvas.isConnected)return;
          const message=document.createElement('p');
          message.className='farm-webgl-note';
          message.textContent='3D rendering is unavailable. Select 2D overview to explore this field.';
          canvas.replaceWith(message);
        });
      }
    }
    panel.querySelectorAll('[data-farm-action]').forEach(el=>{
      el.onclick=()=>{
        const act=el.dataset.farmAction;
        if(act.startsWith('library-')||act.startsWith('farm-')){
          continuePlayback=act.startsWith('farm-')&&Boolean(timer);
          continueAction=act.startsWith('farm-')&&originTime!==null&&elapsed()<1;
          window.navigate(act);return;
        }
        if(act==='prev'||act==='next'){stop();jump(farm.step+(act==='prev'?-1:1));return;}
        if(act==='replay'){jump(farm.step);return;}
        if(act==='play'){
          if(timer){stop();freeze();renderFarm();}
          else if(farm.step===archive.length-1){jump(0,true);}
          else {startMotion(elapsed()<1?elapsed():0);nextAfterAction();renderFarm();}
          return;
        }
        if(act==='close'){setSelection(null);return;}
        if(act.startsWith('device-')){setSelection(act.slice(7));return;}
        if(!top){
          if(act==='reset')orbit?.reset();
          if(act==='minus'||act==='plus')orbit?.zoomBy(act==='minus'?1/1.18:1.18);
          return;
        }
        if(act==='reset')farm.zoom=1;
        if(act==='minus'||act==='plus')farm.zoom=Math.max(.65,Math.min(1.6,farm.zoom+(act==='minus'?-.15:.15)));
        renderOverview(canvas,state);
      };
    });
    const range=panel.querySelector('input[type=range]');
    // Re-rendering on change keeps dragging native until the pointer is released.
    range.oninput=ev=>{pauseControls();freeze();ev.target.style.setProperty('--pos',ev.target.value/Math.max(1,archive.length-1)*100+'%');panel.querySelector('.farm-counter b').textContent=archive[Number(ev.target.value)].step;};
    range.onchange=ev=>{stop();jump(Number(ev.target.value));panel.querySelector('input[type=range]').focus({preventScroll:true});};
    canvas.tabIndex=0;
    canvas.onkeydown=ev=>{
      if(ev.key==='Enter'){ev.preventDefault();setSelection('crop',farm.ridge);}
      if(top && (ev.key==='ArrowLeft'||ev.key==='ArrowRight')){
        ev.preventDefault();setSelection('crop',Math.max(0,Math.min(state.ridges.length-1,farm.ridge+(ev.key==='ArrowLeft'?-1:1))));
      }
    };
    if(top){
      let down;
      canvas.onpointerdown=ev=>{down=[ev.clientX,ev.clientY];canvas.setPointerCapture(ev.pointerId);};
      canvas.onpointercancel=()=>{down=null;};
      canvas.onpointermove=ev=>{if(!down)canvas.style.cursor=canvas.farmHit?.(ev.clientX,ev.clientY)?'pointer':'default';};
      canvas.onpointerup=ev=>{
        if(!down)return;
        const moved=Math.hypot(ev.clientX-down[0],ev.clientY-down[1])>4;
        down=null;if(moved)return;
        const hit=canvas.farmHit?.(ev.clientX,ev.clientY);
        if(hit)setSelection(hit.key,hit.ridge,hit.id);else if(farm.selection)setSelection(null);
      };
    }
  }
  window.drawFarm=function(view) {
    stop();
    const next=window.agl.run;
    if(next!==run){
      const sameRun=next.id===run?.id;
      run=next;data=run.farm;archive=data.archive;devices=data.devices;
      actions=window.FarmMotion.build(run.agent,data.ridge_count);
      stepOptions=archive.map((e,i)=>'<option value="'+i+'">'+e.step+' · '+html(e.tool)+'</option>').join('');
      originTime=null;progress=1;continuePlayback=false;continueAction=false;
      if(sameRun){
        farm.ridge=Math.min(farm.ridge,Math.max(0,data.ridge_count-1));
        farm.step=Math.min(farm.step,archive.length-1);
      }else{
        farm.step=data.initial_step;
        farm.ridge=archive[farm.step].observe?.find(r=>r[2]&&!r[3])?.[0] ?? 0;
        farm.zoom=1;Object.assign(orbitPose,{azimuth:-.45,elevation:.72,zoom:1});
      }
    }
    farm.view=view;farm.selection=null;sensorId=null;
    if(continueAction||continuePlayback)startMotion(progress);
    if(continuePlayback)nextAfterAction();
    continueAction=false;continuePlayback=false;
    if (!data.ridge_count) {
      document.getElementById('rail').replaceChildren();
      document.getElementById('panel').innerHTML='<h1>Farm plots</h1><p>Field geometry unavailable for this run.</p>';
      return;
    }
    renderFarm();
  };
})();
