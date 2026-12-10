(() => {
  'use strict';
  const fields = {default:'Default',crop:'Crop type',cultivar:'Cultivar',spacing:'Seed spacing',depth:'Sowing depth',width:'Ridge width'};
  const symbols = {
    graph:'<circle cx="5" cy="16" r="2.5"/><circle cx="12" cy="5" r="2.5"/><circle cx="20" cy="14" r="2.5"/><path d="m6.6 14 4.1-6.8m3.3-.2 4.5 5.2"/>',
    file:'<path d="M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h6"/>',
    open:'<path d="M6 18 18 6M7 6h11v11"/>',
    reset:'<path d="M5 8a8 8 0 1 1-1 8M4 3v6h6"/>',
    minus:'<path d="M5 12h14"/>',plus:'<path d="M5 12h14m-7-7v14"/>',
    prev:'<path d="m15 5-7 7 7 7"/>',next:'<path d="m9 5 7 7-7 7"/>'
  };
  const icon = name => '<svg class="al-icon" viewBox="0 0 24 24" aria-hidden="true">'+symbols[name]+'</svg>';
  const esc = x => String(x ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const options = (pairs, selected) => pairs.map(([key,label])=>'<option value="'+esc(key)+'"'+(String(selected)===String(key)?' selected':'')+'>'+esc(label)+'</option>').join('');
  const limit = (v,min,max) => Math.max(min,Math.min(max,v));
  const control = (name, label) => '<button type="button" data-control="'+name+'" aria-label="'+esc(label)+'" title="'+esc(label)+'">'+icon(name)+'</button>';
  let requestedCount = 3, lastField = 'depth';

  const rankColors = ['#0c806d', '#346faa', '#a8631e', '#76579b', '#527a39'];
  const rankColor = rank => rankColors[rank % rankColors.length];
  function captionLines(raw, max) {
    const words=String(raw).split(/\s+/), lines=[''];
    for(const word of words) {
      const i=lines.length-1, joined=lines[i] ? lines[i]+' '+word : word;
      if(joined.length<=max || !lines[i])lines[i]=joined;
      else if(lines.length<2)lines.push(word);
      else {lines[i]=lines[i].replace(/…$/,'')+'…';break;}
    }
    return lines.map(line=>line.length>max+1?line.slice(0,max)+'…':line);
  }
  // Positions depend only on the candidate set, independently of highlighting and selection.
  function spherePoints(count) {
    const anchors=[[.72,.52,.46],[-.76,.25,.56],[.22,-.82,.49]];
    if(count<=5) return [...anchors,[-.45,-.61,-.72],[.18,.81,-.59]].slice(0,count)
      .map(point=>point.map(v=>v/Math.hypot(...point)));
    const points = Array.from({length:count}, (_,i)=>{
      const y=1-2*(i+.5)/count, radius=Math.sqrt(1-y*y), angle=i*Math.PI*(3-Math.sqrt(5));
      return [radius*Math.cos(angle), y, radius*Math.sin(angle)];
    });
    const ordered=[];
    for(const direction of anchors.slice(0,count)){
      let best=0, max=-Infinity;
      points.forEach((p,i)=>{
        const score=p.reduce((acc,value,j)=>acc+value*direction[j],0);
        if(score>max){max=score;best=i;}
      });
      ordered.push(points.splice(best,1)[0]);
    }
    return ordered.concat(points);
  }
  function inspector(item, index, pdf) {
    if(!item)return '';
    if(!pdf) return '<article class="al-case"><div class="al-kind">Oracle workflow</div><h2>'+esc(item.title)+'</h2><p>'+esc(item.reason)+'</p><dl><dt>Similarity</dt><dd>'+Number(item.score).toFixed(3)+'</dd></dl>'+
      (index===0?'<a class="al-action" href="#tools-relevant">Compare workflows '+icon('next')+'</a>':'')+
      '<a class="al-source-link" href="/api/oracle/'+encodeURIComponent(item.scenario_id)+'" target="_blank" rel="noopener">Open Oracle record '+icon('open')+'</a></article>';
    const url='/api/document/'+encodeURIComponent(item.source_id)+(item.page?'#page='+item.page:'');
    const location=(item.locator||'').replace(/[^\x20-\x7E§–—]+/g,' ').trim().replace(/^,\s*/,'');
    const details=[['Region',item.region],['Named cultivars',(item.cultivars||[]).join(', ')],
      ['Matching conditions',(item.matched_factors||[]).join(', ')],['Source location',location],['Extraction record',item.record_id]];
    return '<article class="al-paper"><div class="al-paper-head"><a href="'+url+'" target="_blank" rel="noopener" aria-label="Open source PDF"><img src="/assets/covers/source-'+esc(item.source_id)+'.jpg" alt="PDF cover"></a><div><span class="al-kind">'+esc(item.kind)+'</span><h2>'+esc(item.title)+'</h2></div></div>'+
      '<div class="al-meta">'+esc([item.scope,item.year].filter(Boolean).join(' · '))+'</div><strong class="al-value">'+esc(item.value)+'</strong><p>'+esc(item.conditions)+'</p>'+
      '<a class="al-source-link" href="'+url+'" target="_blank" rel="noopener">Open PDF'+(item.page?' · p. '+esc(item.page):'')+' '+icon('open')+'</a>'+
      '<details class="al-evidence-details"><summary>Evidence details</summary><dl>'+details.filter(([,v])=>v).map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd>').join('')+'</dl></details></article>';
  }
  class LibraryOrbit extends HTMLElement {
    disconnectedCallback(){this.release?.();}
  }
  customElements.define('agl-library-orbit', LibraryOrbit);

  function mountOrbit(host, items, {pdf,windowTitle,highlighted,onSelect}) {
    const svg=host.querySelector('svg.al-sphere');
    const scene=svg.querySelector('.al-scene');
    const points=spherePoints(items.length);
    const pointers=new Map();
    const events=new AbortController();
    const listen=(target,name,callback,opts={})=>target.addEventListener(name,callback,{signal:events.signal,...opts});
    const homeYaw=.08,homePitch=.16;
    let yaw=homeYaw,pitch=homePitch,zoom=1,selected=0,k=highlighted,dragged=false,downNode=null,frame=0;
    function project([x,y,z]){
      const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
      const x1=x*cy+z*sy, z1=-x*sy+z*cy;
      return [x1,y*cp-z1*sp,y*sp+z1*cp];
    }
    function draw() {
      frame=0;
      const width=Math.max(1,svg.clientWidth),height=Math.max(1,svg.clientHeight);
      const cx=width/2,cy=height/2, radius=Math.min(width-.5*Math.min(width,90),height-54)*.48*zoom;
      if(width<5||height<5)return;
      svg.setAttribute('viewBox','0 0 '+width+' '+height);
      const screen = point=>{
        const [x,y,z]=project(point), scale=radius*Math.sqrt(15)/(4-z);
        return {x:cx+x*scale,y:cy-y*scale,z};
      };
      const mesh=[];
      function meridianPath(atAngle) {
        const paths=['','']; let previous;
        for(let i=0;i<=64;i++) {
          const q=screen(atAngle(i*Math.PI/32));
          if(previous) {
            const front=(q.z+previous.z)/2>.25 ? 1 : 0;
            paths[front]+='M'+previous.x.toFixed(1)+' '+previous.y.toFixed(1)+'L'+q.x.toFixed(1)+' '+q.y.toFixed(1);
          }
          previous=q;
        }
        for(const [i,d] of paths.entries())mesh.push('<path class="al-grid-'+(i?'front':'back')+'" d="'+d+'"/>');
      }
      for(const latitude of [-55,-28,0,28,55]){
        const a=latitude*Math.PI/180;
        meridianPath(t=>[Math.cos(a)*Math.cos(t),Math.sin(a),Math.cos(a)*Math.sin(t)]);
      }
      for(const longitude of [0,36,72,108,144]){
        const a=longitude*Math.PI/180;
        meridianPath(t=>[Math.cos(a)*Math.cos(t),Math.sin(t),Math.sin(a)*Math.cos(t)]);
      }
      const nodes=points.map((p,i)=>({...screen(p),i})).sort((a,b)=>a.z-b.z);
      const edge=q=>{
        const high=q.i<k;
        return '<line class="al-edge'+(high?' is-highlight':'')+'" x1="'+cx+'" y1="'+cy+'" x2="'+q.x+'" y2="'+q.y+
          '" style="stroke:'+(high?rankColor(q.i):'#87968c')+';opacity:'+(high?.74:.19+.12*q.z)+'"/>';
      };
      const background='<circle cx="'+cx+'" cy="'+cy+'" r="'+radius+'" fill="url(#al-orb-light)" stroke="#b9c9bf" stroke-width="1"/><g class="al-graticule">'+mesh.join('')+'</g>';
      const hubWidth=Math.min(width*.50,180);
      const hubLines=captionLines(windowTitle,Math.floor((hubWidth-12)/6));
      const hubHeight=hubLines.length*14+27;
      const occupied=[{x:cx-hubWidth/2,y:cy-hubHeight/2,w:hubWidth,h:hubHeight}];
      const collides=(b,other)=>b.x<other.x+other.w && b.x+b.w>other.x && b.y<other.y+other.h && b.y+b.h>other.y;
      // Higher-ranked labels reserve space first; ranks remain accessible in the selector at every scale.
      const labels=[],numbered=new Set();
      const priority=[...nodes].filter(q=>q.i<k || q.i===selected).sort((a,b)=>a.i-b.i);
      for(const q of priority){
        const box={x:q.x-9,y:q.y-7,w:18,h:14};
        if(box.x<2 || box.y<2 || box.x+box.w>width-2 || box.y+box.h>height-2 || occupied.some(o=>collides(box,o)))continue;
        occupied.push(box);numbered.add(q.i);
      }
      const labelCandidates=priority.filter(q=>q.i<Math.min(3,k));
      for(const q of labelCandidates){
        if(!numbered.has(q.i))continue;
        const item=items[q.i], lines=captionLines(pdf?item.value:item.title,width<470?17:27);
        const inset=pdf?39:11;
        const w=Math.min(width*.47,Math.max(pdf?91:105,inset+11+Math.max(...lines.map(s=>s.length))*6.25));
        const h=pdf?44:lines.length*14+12;
        for(const [x,y] of [[q.x-w/2,q.y+17],[q.x-w/2,q.y-h-17],[q.x+17,q.y-h/2],[q.x-w-17,q.y-h/2]]){
          const b={x,y,w,h};
          if(x<3||y<3||x+w>width-3||y+h>height-3||occupied.some(o=>collides(b,o)))continue;
          occupied.push(b);
          const cover=pdf?'<image x="6" y="4" width="26" height="36" href="/assets/covers/source-'+esc(item.source_id)+'.jpg"/>':'';
          const title=lines.map((line,n)=>'<text x="'+inset+'" y="'+(h/2+4+(n-(lines.length-1)/2)*14)+'">'+esc(line)+'</text>').join('');
          labels.push('<g class="al-point-label" transform="translate('+x+' '+y+')" data-id="'+q.i+'"><title>'+esc(item.title)+'</title>'+
            '<rect width="'+w+'" height="'+h+'" rx="6" style="stroke:'+rankColor(q.i)+'"/>'+cover+title+'</g>');
          break;
        }
      }
      const dot=q=>{
        const top=q.i<k,active=q.i===selected;
        const r=top?11.8+(q.i===0?2:0)+q.z:2.6+(q.z+1)*1.8;
        const text='#'+(q.i+1)+' · '+items[q.i].title;
        return '<g class="al-node '+(top?'is-highlight ':'')+(active?'is-selected':'')+'" data-id="'+q.i+'" transform="translate('+q.x.toFixed(2)+' '+q.y.toFixed(2)+')" role="button" aria-label="'+esc(text)+'"><title>'+esc(text)+'</title>'+
          '<circle class="al-hit" r="'+Math.max(r+4,10)+'"/>'+(active?'<circle class="al-selection" r="'+(r+4)+'"/>':'')+
          '<circle class="al-dot" r="'+r+'" fill="'+(top?rankColor(q.i):(q.z<.25?'#d1d7d3':'#a8b5ad'))+'"/>'+
          (numbered.has(q.i)?'<text class="al-rank" y="0.5">'+(q.i+1)+'</text>':'')+'</g>';
      };
      const hub='<g class="al-hub" transform="translate('+cx+' '+cy+')"><title>'+esc(windowTitle)+'</title>'+
        '<rect x="'+(-hubWidth/2)+'" y="'+(-hubHeight/2)+'" width="'+hubWidth+'" height="'+hubHeight+'" rx="12"/>'+
        '<text class="al-hub-kicker" y="'+(14-hubHeight/2)+'">CURRENT SCENARIO</text>'+
        hubLines.map((line,n)=>'<text class="al-hub-name" y="'+(31+n*14-hubHeight/2)+'">'+esc(line)+'</text>').join('')+'</g>';
      // Active targets sit above other points at a shared projection. The list also reaches every node.
      const ordered=nodes.filter(q=>q.i>=k&&q.i!==selected).concat(nodes.filter(q=>q.i<k&&q.i!==selected),nodes.filter(q=>q.i===selected));
      scene.innerHTML=background+nodes.filter(q=>q.i>=k).map(edge).join('')+nodes.filter(q=>q.i<k).map(edge).join('')+
        ordered.map(dot).join('')+hub+labels.join('');
    }
    function schedule(){if(!frame)frame=requestAnimationFrame(draw);}
    function setZoom(next){zoom=limit(next,.6,2.6);schedule();}
    function reset(){yaw=homeYaw;pitch=homePitch;zoom=1;schedule();}
    function select(id){if(id>=0&&id<items.length){selected=id;onSelect(id);schedule();}}
    function distance(){const [a,b]=pointers.values();return Math.hypot(a.x-b.x,a.y-b.y);}
    listen(svg,'pointerdown',e=>{
      if(e.button!==0||pointers.size>=2)return;
      svg.focus({preventScroll:true});svg.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId,{x:e.clientX,y:e.clientY,ox:e.clientX,oy:e.clientY});
      dragged=pointers.size>1;downNode=e.target.closest('[data-id]')?.dataset.id;
      host.classList.add('is-dragging');
    });
    listen(svg,'pointermove',e=>{
      const point=pointers.get(e.pointerId);if(!point)return;
      const dx=e.clientX-point.x,dy=e.clientY-point.y,prev=pointers.size===2?distance():0;
      point.x=e.clientX;point.y=e.clientY;
      if(prev>0){dragged=true;setZoom(zoom*distance()/prev);return;}
      if(Math.hypot(e.clientX-point.ox,e.clientY-point.oy)>3)dragged=true;
      if(dragged){yaw+=dx*.008;pitch=limit(pitch-dy*.008,-Math.PI/2,Math.PI/2);schedule();}
    });
    function releasePointer(e,activate){
      if(!pointers.has(e.pointerId))return;
      if(activate && !dragged && downNode!=null)select(Number(downNode));
      pointers.delete(e.pointerId);
      if(!pointers.size)host.classList.remove('is-dragging');
    }
    listen(svg,'pointerup',e=>releasePointer(e,true));
    listen(svg,'pointercancel',e=>releasePointer(e,false));
    listen(svg,'lostpointercapture',e=>releasePointer(e,false));
    listen(svg,'click',e=>{if(e.detail===0 && e.target.closest('[data-id]'))select(Number(e.target.closest('[data-id]').dataset.id));});
    listen(svg,'wheel',e=>{e.preventDefault();setZoom(zoom*Math.exp(-limit(e.deltaY,-120,120)*.002));},{passive:false});
    listen(svg,'keydown',e=>{
      const turn=.17;
      switch(e.key){
        case 'ArrowLeft':yaw-=turn;break;case 'ArrowRight':yaw+=turn;break;
        case 'ArrowUp':pitch=limit(pitch+turn,-Math.PI/2,Math.PI/2);break;
        case 'ArrowDown':pitch=limit(pitch-turn,-Math.PI/2,Math.PI/2);break;
        case '+':case '=':setZoom(zoom*1.18);break;case '-':setZoom(zoom/1.18);break;
        case 'Home':reset();break;default:return;
      }
      e.preventDefault();schedule();
    });
    listen(host.querySelector('[data-control="plus"]'),'click',()=>setZoom(zoom*1.18));
    listen(host.querySelector('[data-control="minus"]'),'click',()=>setZoom(zoom/1.18));
    listen(host.querySelector('[data-control="reset"]'),'click',reset);
    const resize=new ResizeObserver(schedule);resize.observe(svg);
    host.release=()=>{
      events.abort();resize.disconnect();if(frame)cancelAnimationFrame(frame);pointers.clear();
    };
    schedule();
    return {select,setHighlight(count){k=count;schedule();}};
  }

  window.disposeLibraryView=()=>document.querySelector('agl-library-orbit')?.release?.();
  window.drawLibrary = function(view){
    const {run,library}=window.agl, key=view.split('-').pop(), field=Object.hasOwn(fields,key)?key:'default';
    const pdf=field!=='default';
    if(pdf)lastField=field;
    const rows=pdf?library.evidence[field]||[]:library.neighbors;
    const count=Math.min(requestedCount,rows.length);
    const kind=pdf?'sources':'workflows';
    const rail=document.getElementById('rail'),panel=document.getElementById('panel');
    const collection=(key,symbol,caption,active)=>'<button class="al-collection '+(active?'is-active':'')+'" data-lib="'+key+'">'+icon(symbol)+esc(caption)+'</button>';
    rail.innerHTML='<div class="al-rail"><h3>Source collection</h3>'+collection('default','graph','Scenario workflows',!pdf)+collection(lastField,'file','PDF evidence',pdf)+'</div>';
    const heading=pdf?fields[field]+' evidence':'Related L3 scenarios';
    const ranges=rows.map((_,i)=>[i+1,i+1]);
    const name=run.title || run.scenario_id;
    panel.innerHTML='<section class="al-view"><header class="al-heading"><h1>Agronomic Library</h1><div class="al-selectors"><label>Explore <select id="al-field">'+options(Object.entries(fields),field)+'</select></label><label>Top k <select id="al-k" '+(!count?'disabled':'')+'>'+options(ranges,count)+'</select></label></div></header>'+
      (rows.length?'<div class="al-workspace"><div class="al-visual"><header class="al-graph-top">'+icon('graph')+'<div><h2>'+esc(heading)+'</h2></div></header>'+
        '<agl-library-orbit><svg class="al-sphere" tabindex="0" role="group" aria-label="Interactive sphere, '+rows.length+' ranked '+kind+'" aria-describedby="al-gestures"><defs><radialGradient id="al-orb-light" cx="32%" cy="24%" r="80%"><stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="#f2f7f3"/><stop offset=".78" stop-color="#dbe7de"/><stop offset="1" stop-color="#b7cbbf"/></radialGradient></defs><g class="al-scene"></g></svg><div class="al-camera" role="group" aria-label="Graph view">'+control('minus','Zoom out')+control('plus','Zoom in')+control('reset','Reset view')+'</div></agl-library-orbit>'+
        '<div class="al-legend"><span><i class="al-key-top"></i><b id="al-count">'+count+'</b> highlighted</span><span><i class="al-key-other"></i>'+rows.length+' '+kind+'</span></div>'+
        '<div id="al-gestures">Drag to rotate · Scroll to zoom<span> · Arrow keys rotate, Home resets</span></div></div>'+
        '<aside class="al-inspector" aria-label="Candidate details"><div class="al-inspect-nav"><label for="al-candidate">Inspect '+(pdf?'source':'workflow')+'</label><div class="al-stepper">'+control('prev','Previous candidate')+control('next','Next candidate')+'</div></div>'+
        '<select id="al-candidate">'+options(rows.map((r,i)=>[i,'#'+(i+1)+' · '+r.title]),0)+'</select><div class="al-inspected"></div></aside></div>':
        '<p class="al-empty">No indexed '+(pdf?'PDF evidence for this field.':'comparison workflows for this scenario.')+'</p>')+
      '</section>';
    rail.querySelectorAll('[data-lib]').forEach(b=>b.onclick=()=>window.navigate('library-'+b.dataset.lib));
    panel.querySelector('#al-field').onchange=e=>window.navigate('library-'+e.target.value);
    if(!rows.length)return;
    const candidate=panel.querySelector('#al-candidate'),previous=panel.querySelector('[data-control="prev"]'),next=panel.querySelector('[data-control="next"]');
    function inspect(i){
      candidate.value=String(i);previous.disabled=i===0;next.disabled=i===rows.length-1;
      panel.querySelector('.al-inspected').innerHTML=inspector(rows[i],i,pdf);
    }
    inspect(0);
    const orbit=mountOrbit(panel.querySelector('agl-library-orbit'),rows,{pdf,windowTitle:name,highlighted:count,onSelect:inspect});
    candidate.onchange=()=>orbit.select(Number(candidate.value));
    previous.onclick=()=>orbit.select(Number(candidate.value)-1);
    next.onclick=()=>orbit.select(Number(candidate.value)+1);
    panel.querySelector('#al-k').onchange=e=>{
      requestedCount=Number(e.target.value);panel.querySelector('#al-count').textContent=requestedCount;
      orbit.setHighlight(requestedCount);
    };
  };
})();
