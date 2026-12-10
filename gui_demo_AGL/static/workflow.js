(() => {
  "use strict";

  let data, scope, appOrder, state;
  let boundRun;
  const marks = {
    TractorApp: "M2 14h3l2-6h6l3 6h2m-11-6V5h4m7 9 3 1M4 14a3 3 0 1 0 .1 0m12-2a4 4 0 1 0 .1 0",
    FarmWorldApp: "m3 10 9-6 9 6v9H3Zm5 9v-6h8v6m-9-9h10",
    WeatherApp: "M7 18a4 4 0 0 1-1-8 6 6 0 0 1 11-1 4.5 4.5 0 0 1 0 9Z",
    SensorApp: "M12 20V9m-3 4a5 5 0 0 1 0-7m6 7a5 5 0 0 0 0-7M6 16a9 9 0 0 1 0-13m12 13a9 9 0 0 0 0-13",
    Robot0: "M4 10h16v8H4Zm4 4h1m6 0h1m-4-4V5h3M6 18v2m12-2v2",
    Mavic3M: "m7 7 10 10M7 17 17 7M4 4h5v5H4Zm11 0h5v5h-5ZM4 15h5v5H4Zm11 0h5v5h-5Z",
    Matrice4T: "m7 7 10 10M7 17 17 7M4 4h5v5H4Zm11 0h5v5h-5ZM4 15h5v5H4Zm11 0h5v5h-5Z",
    FieldOpsApp: "M4 15 17 4l3 3L7 19H4Zm8-6 3 3",
    SystemApp: "M4 4h16v13H4Zm4 16h8m-4-3v3M7 8l2 2-2 2m4 0h4",
    AgentUserInterface: "M3 5h18v12H9l-4 4v-4H3Zm4 5h10",
    search: "M10 4a6 6 0 1 1 0 12 6 6 0 0 1 0-12Zm5 11 5 5",
    arrow: "m9 5 7 7-7 7", check: "m5 12 4 4L19 6", error: "m6 6 12 12M18 6 6 18",
    tool: "m6 18 5-5a5 5 0 0 1 5-7l-2 3 2 2 3-2a5 5 0 0 1-7 5l-5 6Z",
    rows: "M3 5h18v4H3Zm0 10h18v4H3Z", compare: "M3 7h16m-3-3 3 3-3 3M21 17H5l3-3m-3 3 3 3",
    next: "m9 5 7 7-7 7", prev: "m15 5-7 7 7 7", pin: "m9 4 8 2-2 3v4l2 2-12-3 4-1 2-4Z M10 14l-2 7"
  };
  const colors = {TractorApp:"#637f68", FarmWorldApp:"#687e92", WeatherApp:"#9b805a",
    SensorApp:"#698c90", Robot0:"#8a7b9b", Mavic3M:"#789793", Matrice4T:"#789793",
    FieldOpsApp:"#928d6b", SystemApp:"#7a838d", AgentUserInterface:"#8b8290"};
  function useRun() {
    const {run, peer} = window.agl;
    if (boundRun === run) return;
    boundRun = run;
    graphObserver?.disconnect();
    unfilteredStep = null;
    data = {agent:run.agent, exposed:run.exposed, oracle:peer};
    scope = new Map();
    for (const tool of data.exposed) {
      const app=tool.split("__")[0];
      if (!scope.has(app)) scope.set(app,[]);
      scope.get(app).push(tool);
    }
    appOrder = [...scope.keys()].sort((a,b)=>a.localeCompare(b));
    if (scope.has("TractorApp")) appOrder = ["TractorApp",...appOrder.filter(a=>a!=="TractorApp")];
    state = {query:"",selectedApp:"",selectedTool:"",expanded:new Set(),full:new Set(),
      current:data.agent[0],other:data.oracle.find(e=>e.tool.endsWith("__plant_seeds"))||data.oracle[0],view:""};
  }
  let shell;
  let callLookup;
  let inspector;
  let rail;
  let unfilteredStep;

  function el(tag, cls, content) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (content !== undefined) node.textContent = content;
    return node;
  }
  function icon(key) {
    return '<svg aria-hidden="true" class="wf-ico" viewBox="0 0 24 24"><path d="'+(marks[key] || marks.tool)+'"/></svg>';
  }
  function withIcon(node, key) { node.insertAdjacentHTML("afterbegin", icon(key)); return node; }
  function button(cls, label, callback) {
    const btn=el("button", cls, label);
    btn.type="button"; btn.addEventListener("click",callback);
    return btn;
  }
  function iconButton(key, title, handler) {
    const b=withIcon(button("wf-iconBtn","",handler),key);
    b.title=title; b.setAttribute("aria-label",title);
    return b;
  }
  const appOf = item => item.tool.split("__")[0];
  const nameOf = item => item.tool.split("__")[1];
  const titleCase = name => {
    const s=name.replaceAll("_"," ");
    return s[0].toUpperCase()+s.slice(1);
  };
  const isComparison = () => state.view==="tools-relevant";
  function colorize(node, app) { node.style.setProperty("--app-color", colors[app] || "#76828a"); }
  function setFilter(app = "", tool = "", query = "") {
    const filtering = Boolean(app || tool || query.trim());
    if (filtering && !unfilteredStep) unfilteredStep = state.current;
    if (!filtering && unfilteredStep) {
      state.current = unfilteredStep;
      unfilteredStep = null;
    }
    state.selectedApp = app;
    state.selectedTool = tool;
    state.query = query;
    shell.querySelector(".wf-search input").value = query;
    renderRail();
    renderSurface();
  }
  function renderRail() {
    rail.replaceChildren();
    const header=el("div","wf-railHeading");
    header.append(el("span","","Exposed tools"),el("span","wf-badge",String(data.exposed.length)));
    rail.append(header);
    const groups=el("div","wf-railGroups");
    for (const app of appOrder.filter(a=>scope.has(a))) {
      const tools=scope.get(app);
      const section=el("section","wf-railGroup");
      const open=state.expanded.has(app);
      const toggle=button("wf-groupButton","",()=>{
        if (state.selectedApp === app) {
          state.expanded.delete(app);
          setFilter();
        } else {
          state.expanded.clear();
          state.expanded.add(app);
          setFilter(app);
        }
        rail.querySelector('[data-app-filter="'+app+'"]').focus({preventScroll:true});
      });
      toggle.dataset.appFilter=app;
      toggle.setAttribute("aria-pressed",String(state.selectedApp===app));
      toggle.setAttribute("aria-expanded",String(open));
      toggle.title=state.selectedApp===app?"Show all apps":"Show only "+app;
      colorize(toggle,app);
      toggle.append(withIcon(el("i","wf-appMark"),app),el("span","wf-groupName",app),
        el("span","wf-count",String(tools.length)),withIcon(el("i","wf-caret"),"arrow"));
      section.append(toggle);
      if (open) {
        const list=el("div","wf-toolList");
        // Keep the main configuration actions visible while browsing the catalog.
        const priority=["form_ridges","load_seeds","plant_seeds","replant_seeds"];
        let visible=tools;
        if (tools.length>7 && !state.full.has(app)) {
          visible=tools.filter(t=>priority.includes(t.split("__")[1]));
          if (!visible.length) visible=tools.slice(0,4);
        }
        for (const tool of visible) {
          const picked=tool===state.selectedTool;
          const b=button("wf-tool"+(picked?" wf-chosen":""),tool.split("__")[1],()=>{
            setFilter(app, picked ? "" : tool);
            rail.querySelector('[data-tool-filter="'+tool+'"]').focus({preventScroll:true});
          });
          b.dataset.toolFilter=tool;
          b.setAttribute("aria-pressed",String(picked)); list.append(b);
        }
        if (tools.length>7) list.append(button("wf-more",state.full.has(app)?"Show fewer tools":"Show all "+tools.length+" tools",()=>{
          if (state.full.has(app)) state.full.delete(app); else state.full.add(app);
          renderRail();
        }));
        section.append(list);
      }
      groups.append(section);
    }
    rail.append(groups);
  }
  function safeJSON(value) {
    if (value==null) return "Output unavailable";
    return JSON.stringify(value,null,2).replace(/\[\n([\s\d,.\-\n]+)\n\s*\]/g, (full,body)=>{
      const short="["+body.trim().split(/,\s*/).join(", ")+"]";
      return short.length<70?short:full;
    });
  }
  function paintJSON(pre, value) {
    const source=safeJSON(value);
    const token=/"(?:\\.|[^"\\])*"(?=\s*:)|"(?:\\.|[^"\\])*"|\b(?:true|false|null)\b|-?\b\d+(?:\.\d+)?\b/g;
    let end=0; let hit;
    while ((hit=token.exec(source))) {
      pre.append(source.slice(end,hit.index));
      const key=hit[0][0]==='"' && /^\s*:/.test(source.slice(token.lastIndex));
      pre.append(el("span",key?"wf-jsonKey":hit[0][0]==='"'?"wf-jsonString":"wf-jsonNumber",hit[0]));
      end=token.lastIndex;
    }
    pre.append(source.slice(end));
  }
  function inspect(entry, source) {
    if (!entry) {inspector.hidden=true;return;}
    inspector.hidden=false; inspector.replaceChildren();
    const head=el("header","wf-inspectorHead");
    const heading=el("div","wf-inspectorTitle");
    heading.append(el("span","wf-stepLabel",(source==="oracle"?"Call ":"Step ")+entry.index),
      el("strong","",nameOf(entry)),el("span","wf-inspectorApp",appOf(entry)));
    const meta=el("div","wf-meta");
    if (entry.time) meta.append(el("time","wf-time",entry.time.slice(5,16).replace(" "," · ")));
    meta.append(el("span","wf-outcome"+(entry.error?" wf-failed":""),entry.error?"Tool error":"Executed"));
    head.append(heading,meta); inspector.append(head);
    const body=el("div","wf-io");
    for (const [label,value] of [["Input",entry.input],["Output",entry.output]]) {
      const pane=el("section","wf-ioPane");
      const hdr=el("header","wf-ioHead");
      hdr.append(el("strong","",label),el("span","","JSON"));
      const pre=el("pre","wf-json"); pre.tabIndex=0; pre.setAttribute("aria-label",label+" JSON");
      paintJSON(pre,value); pane.append(hdr,pre); body.append(pane);
    }
    inspector.append(body);
    if (source==="oracle") heading.lastChild.title=entry.id;
  }
  function matches(entry) {
    return (!state.selectedApp || appOf(entry)===state.selectedApp) &&
      (!state.selectedTool || entry.tool===state.selectedTool) &&
      (!state.query || appOf(entry).toLowerCase().includes(state.query.trim().toLowerCase()));
  }
  function argsCaption(entry) {
    const a=entry.input || {};
    if (a.start_ridge!=null && a.end_ridge!=null) return "Ridges "+a.start_ridge+"–"+a.end_ridge;
    if (a.ridge_width_m!=null) return a.ridge_width_m.toFixed(2)+" m";
    if (a.seed_type) return a.seed_type;
    if (a.implement) return titleCase(a.implement);
    if (a.kg!=null) return a.kg.toLocaleString("en-US")+" kg";
    if (a.days!=null) return a.days+(Number(a.days)===1?" day":" days");
    return (entry.time || "").slice(11,16);
  }
  function selectCall(entry,source) {
    if (source==="agent") {
      state.current=entry;
      window.workflowSelectedStep=entry.index;
    }
    if (isComparison()) { state.compSource=source; if(source==="oracle") state.other=entry; }
    for (const b of shell.querySelectorAll(".wf-call.wf-active")) {
      b.classList.remove("wf-active"); b.setAttribute("aria-pressed","false");
    }
    const id=source+"-"+entry.index;
    let btn=callLookup.get(id);
    if (btn) { btn.classList.add("wf-active"); btn.setAttribute("aria-pressed","true"); }
    inspect(entry,source);
  }
  function card(entry,source) {
    const btn=button("wf-call","",()=>selectCall(entry,source));
    btn.setAttribute("aria-pressed","false"); btn.title=(source==="agent"?"Step ":"Call ")+entry.index+" · "+entry.tool;
    btn.dataset.source=source;
    btn.dataset.step=entry.index;
    colorize(btn,appOf(entry));
    const top=el("span","wf-callMeta");
    top.append(el("span","wf-callNum",String(entry.index).padStart(3,"0")));
    if (entry.error) {
      const outcome=el("span","wf-cardError","Tool error");
      top.append(outcome);
      btn.title+=" · Tool error";
    }
    btn.setAttribute("aria-label",btn.title);
    btn.append(top,el("strong","",titleCase(nameOf(entry))),el("small","",argsCaption(entry)));
    const preview=()=>inspect(entry,source);
    const restore=()=>{
      const [e,s]=selected(); inspect(e,s);
    };
    btn.addEventListener("mouseenter",preview); btn.addEventListener("mouseleave",restore);
    btn.addEventListener("focus",preview); btn.addEventListener("blur",restore);
    callLookup.set(source+"-"+entry.index,btn);
    return btn;
  }
  function selected() {
    const other=isComparison() && state.compSource==="oracle";
    return [other?state.other:state.current,other?"oracle":"agent"];
  }
  function buildLane(title,subtitle,entries,source,app,showAll) {
    const row=el("section","wf-lane"+(showAll?" wf-compareLane":""));
    colorize(row,app);
    const label=el("div","wf-laneLabel");
    label.append(withIcon(el("i","wf-laneMark"),showAll?(source==="agent"?"rows":"compare"):app));
    const titleBox=el("div");
    titleBox.append(el("strong","",title),el("small","",subtitle));
    label.append(titleBox);
    const track=el("div","wf-track"); track.tabIndex=0; track.setAttribute("aria-label",title+" calls in order");
    let last=0;
    for (const entry of entries) {
      if (entry.index>last+1) {
        const gap=el("span","wf-gap","…");
        gap.title=(entry.index-last-1)+" intervening calls";track.append(gap);
      } else if(last>0) track.append(el("span","wf-connector"));
      track.append(card(entry,source)); last=entry.index;
    }
    if (!entries.length) track.append(el("p","wf-noCalls","No matching calls"));
    row.append(label,track);
    const pager=el("div","wf-pager");
    const shift=(n)=>track.scrollBy({left:n*Math.max(170,track.clientWidth*.8),behavior:"smooth"});
    const back=iconButton("prev","Earlier calls in "+title,()=>shift(-1));
    const forward=iconButton("next","Later calls in "+title,()=>shift(1));
    function setArrows() {
      back.disabled=track.scrollLeft<2;
      forward.disabled=track.scrollLeft+track.clientWidth>=track.scrollWidth-2;
    }
    track.addEventListener("scroll",setArrows,{passive:true});
    pager.append(back,forward); row.append(pager);
    requestAnimationFrame(()=>{
      if (!row.isConnected) return;
      const defaultPeer=source==="agent" && isComparison() && state.compSource==="oracle" &&
        state.current === data.agent[0] && !state.query && !state.selectedTool && !state.selectedApp;
      const anchor=source==="oracle"?state.other:defaultPeer?(data.agent.find(e=>!e.error && e.tool.endsWith("__plant_seeds")) || state.current):state.current;
      const target=entries.find(e=>e.index===anchor?.index);
      if (target && (showAll || app===appOf(anchor))) {
        const b=callLookup.get(source+"-"+target.index);
        if (b) {
          const earlier=Math.max(0,Math.floor((track.clientWidth-b.offsetWidth)/(b.offsetWidth+18)));
          const first=entries[Math.max(0,entries.indexOf(target)-earlier)];
          const firstButton=callLookup.get(source+"-"+first.index);
          if(firstButton) track.scrollLeft=Math.max(0,firstButton.offsetLeft-2);
          if(b.offsetLeft+b.offsetWidth>track.scrollLeft+track.clientWidth) {
            track.scrollLeft=b.offsetLeft+b.offsetWidth-track.clientWidth+2;
          }
        }
      }
      setArrows();
    });
    return row;
  }
  let graphObserver;

  function svg(tag, attributes) {
    const node = document.createElementNS("http://www.w3.org/2000/svg",tag);
    Object.entries(attributes).forEach(([k,v])=>node.setAttribute(k,String(v)));
    return node;
  }
  function addTimeArrow(chart, before, after, origin, destination) {
    const horizontal = Math.max(0,(destination.x-origin.x)/2);
    const midpoint = origin.x+horizontal;
    const turn = Math.sign(destination.y-origin.y);
    const radius = Math.min(7,horizontal*.6);
    let line = "M "+origin.x+" "+origin.y;
    if (turn) {
      line += " H "+(midpoint-radius)+" Q "+midpoint+" "+origin.y+" "+midpoint+" "+(origin.y+turn*radius);
      line += " V "+(destination.y-turn*radius)+" Q "+midpoint+" "+destination.y+" "+(midpoint+radius)+" "+destination.y;
    }
    line += " H "+destination.x;
    const path = svg("path",{class:"wf-timeArrow",d:line,"data-from":before.index,"data-to":after.index,
      "marker-end":"url(#wf-time-tip)"});
    chart.append(path);
    if (after.index===before.index+1) return;
    const first=before.index+1, last=after.index-1, count=last-first+1;
    const omitted=el("span","wf-timeOmission","…");
    omitted.style.left=midpoint+"px";
    omitted.style.top=(origin.y+destination.y)/2+"px";
    const name=count===1?"Step "+first+" hidden":"Steps "+first+"–"+last+" hidden · "+count+" calls";
    omitted.title=name;
    omitted.setAttribute("aria-label",name); omitted.tabIndex=0;
    chart.parentElement.append(omitted);
  }
  function renderTimeEdges(plot, edges, calls) {
    plot.querySelectorAll(".wf-timeOmission").forEach(node=>node.remove());
    edges.querySelectorAll(".wf-timeArrow").forEach(node=>node.remove());
    const area=plot.getBoundingClientRect();
    const cards=calls.map(entry=>callLookup.get("agent-"+entry.index).getBoundingClientRect());
    for (let i=1;i<calls.length;i++) {
      const before=calls[i-1],after=calls[i];
      const a=cards[i-1],b=cards[i];
      addTimeArrow(edges,before,after,{x:a.right-area.left+1,y:a.top+a.height/2-area.top},
        {x:b.left-area.left-3,y:b.top+b.height/2-area.top});
    }
  }
  function chronology(calls, heading) {
    const view=el("div","wf-timeViewport");
    view.tabIndex=0; view.setAttribute("aria-label","Shared workflow timeline");
    const grid=el("div","wf-timeGrid");
    const apps=[...new Set(calls.map(appOf))];
    const columns=Math.max(3,calls.length);
    grid.style.setProperty("--visible-calls",columns);
    const labels=el("div","wf-timeLabels");
    const plot=el("div","wf-timePlot");
    // All steps and App lanes use one coordinate system across the entire run.
    for (const app of apps) {
      const label=el("div","wf-timeLane");
      label.dataset.app=app; colorize(label,app);
      label.append(withIcon(el("i","wf-laneMark"),app),el("strong","",app)); labels.append(label);
      plot.append(el("div","wf-timeBand"));
    }
    const edges=svg("svg",{class:"wf-timeEdges","aria-hidden":"true"});
    const defs=svg("defs",{}),marker=svg("marker",{id:"wf-time-tip",markerWidth:7,markerHeight:7,
      refX:5,refY:3.5,orient:"auto",markerUnits:"userSpaceOnUse"});
    marker.append(svg("path",{d:"M0,0.5 L6,3.5 L0,6.5 Z",fill:"#748e83"}));
    defs.append(marker);edges.append(defs);plot.append(edges);
    for (const [col,entry] of calls.entries()) {
      const node=card(entry,"agent");
      node.dataset.step=entry.index;node.dataset.app=appOf(entry);
      node.style.setProperty("--column",col+.5);
      node.style.setProperty("--row",apps.indexOf(appOf(entry))+.5);
      plot.append(node);
    }
    grid.append(labels,plot); view.append(grid);
    const pager=el("div","wf-timePager");
    const range=el("span","wf-timeRange");
    const columnWidth=()=>plot.getBoundingClientRect().width/columns;
    function shift(direction) {
      view.scrollBy({left:direction*5*columnWidth(),behavior:"smooth"});
    }
    const earlier=iconButton("prev","Previous steps",()=>shift(-1));
    const later=iconButton("next","Next steps",()=>shift(1));
    pager.append(range,earlier,later); heading.append(pager);
    function updateRange() {
      const width=columnWidth();
      if (!width) return;
      const first=Math.min(calls.length-1, Math.floor((view.scrollLeft+1)/width));
      const available=view.clientWidth-labels.offsetWidth;
      const last=Math.min(calls.length-1, Math.max(first,Math.ceil((view.scrollLeft+available-1)/width)-1));
      range.textContent="Steps "+calls[first].index+"–"+calls[last].index;
      earlier.disabled=view.scrollLeft<2;
      later.disabled=view.scrollLeft+view.clientWidth>=view.scrollWidth-2;
    }
    view.addEventListener("scroll",updateRange,{passive:true});
    graphObserver=new ResizeObserver(()=>{
      if(!plot.isConnected)return;
      renderTimeEdges(plot,edges,calls);
      updateRange();
    });
    graphObserver.observe(plot);
    graphObserver.observe(view);
    requestAnimationFrame(()=>{
      if(!view.isConnected) return;
      const active=calls.findIndex(entry=>entry.index===state.current.index);
      const available=view.clientWidth-labels.offsetWidth;
      if (active>=0 && (active+1)*columnWidth()>available) {
        view.scrollLeft=active*columnWidth()-available*.45;
      }
      const selectedCard=plot.querySelector('.wf-call[aria-pressed="true"]');
      if (selectedCard) {
        const rowBottom=selectedCard.getBoundingClientRect().bottom-view.getBoundingClientRect().top;
        if (rowBottom>view.clientHeight) view.scrollTop+=rowBottom-view.clientHeight+4;
      }
      updateRange();
    });
    return view;
  }
  function renderSurface() {
    graphObserver?.disconnect();
    callLookup=new Map();
    const surface=shell.querySelector(".wf-surface"); surface.replaceChildren();
    const current=data.agent.filter(matches);
    const oracle=data.oracle.filter(matches);
    const currentMode=isComparison();
    const h=el("header","wf-surfaceHead");
    const left=el("div","wf-surfaceTitle");
    left.append(withIcon(el("span","wf-surfaceIcon"),currentMode?"compare":"rows"),
      el("h2","",currentMode?"Workflow comparison":"App lanes"));
    h.append(left,el("small","",currentMode?"Top 1 · Relevant execution":current.length+" calls"));
    surface.append(h);
    const lanes=el("div","wf-lanes"+(currentMode?" wf-paired":" wf-chronology"));
    if (currentMode) {
      lanes.append(
        buildLane("Current workflow",window.agl.run.title,current,"agent","TractorApp",true),
        buildLane("Relevant execution",window.agl.library.neighbors[0]?.title || "No match",oracle,"oracle","FarmWorldApp",true));
    } else {
      if (current.length) lanes.append(chronology(current,h));
      else lanes.append(el("p","wf-noCalls","No recorded calls match this filter."));
    }
    surface.append(lanes);
    let [e,s]=selected();
    if (!e || !matches(e)) {
      if (currentMode && oracle.length && (s==="oracle" || !current.length)) {e=oracle[0];s="oracle";}
      else {e=current[0];s="agent";}
    }
    if(e) selectCall(e,s); else inspect(null);
    const reset=shell.querySelector(".wf-reset"); reset.hidden=!state.query&&!state.selectedTool&&!state.selectedApp;
    const filterLabel=state.selectedTool?nameOf({tool:state.selectedTool}):state.selectedApp;
    reset.textContent=filterLabel?filterLabel+" ×":"Clear";
    reset.setAttribute("aria-label","Clear workflow filters");
  }
  window.drawWorkflow = function(view) {
    useRun();
    state.view=view;
    if (isComparison() && !state.compSource) state.compSource="oracle";
    const panel=document.getElementById("panel"); panel.replaceChildren();
    const railHost=document.getElementById("rail"); railHost.replaceChildren();
    rail=el("div","wf-rail"); railHost.append(rail);
    shell=el("div","wf-shell"); panel.append(shell);
    window.workflowSelectedStep=state.current?.index;
    const top=el("header","wf-header");
    const tt=el("div","wf-title");tt.append(el("h1","","Agent workflow"),el("p","",window.agl.run.title));
    const segmented=el("div","wf-switch"); segmented.setAttribute("aria-label","Workflow view");
    for (const [route,label,m] of [["tools-current","Current workflow","rows"],["tools-relevant","Most relevant","compare"]]) {
      const b=withIcon(button(view===route?"wf-on":"",label,()=>window.navigate(route)),m);
      b.setAttribute("aria-pressed",String(view===route));segmented.append(b);
    }
    top.append(tt,segmented); shell.append(top);
    const toolbar=el("div","wf-toolbar");
    const search=withIcon(el("label","wf-search"),"search"); const input=el("input");
    input.type="search";input.placeholder="Find an app";input.value=state.query;
    input.setAttribute("aria-label","Find an app");input.setAttribute("list","wf-app-suggestions");
    const choices=el("datalist");choices.id="wf-app-suggestions";
    for (const app of appOrder.filter(a=>scope.has(a))) {const o=el("option");o.value=app;choices.append(o);}
    input.addEventListener("input",()=>setFilter("","",input.value));
    search.append(input,choices);
    const reset=button("wf-reset","Clear",()=>{
      setFilter(); input.focus();
    });
    toolbar.append(search,reset);shell.append(toolbar,el("div","wf-surface"));
    inspector=el("section","wf-inspector");shell.append(inspector);renderRail();renderSurface();
  };
})();
