(() => {
  "use strict";
  const modes = {farm:"Farm plots",tools:"Agent tools",library:"Agronomic Knowledge Library"};
  const views = new Set(["farm-3d","farm-2d","tools-current","tools-relevant",
    "library-default","library-crop","library-cultivar","library-spacing","library-depth","library-width"]);
  const panel=document.getElementById("panel"), rail=document.getElementById("rail");
  const runs=document.getElementById("run-select"), versions=document.getElementById("version-select");
  const dialog=document.getElementById("editor-dialog");
  let latest=0, requested;
  window.agl = {};
  window.apiJSON = async function(path, body) {
    const response=await fetch(path, body===undefined ? {cache:"no-store"} :
      {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    if (!response.ok) {
      const err=await response.json().catch(()=>({}));
      throw Error(err.error || "Request failed ("+response.status+").");
    }
    return response.json();
  };
  function params() {return new URLSearchParams(location.search);}
  function viewName() {
    const v=location.hash.slice(1);
    return views.has(v)?v:"farm-3d";
  }
  function releaseView() {
    window.disposeFarmView?.();
    window.disposeLibraryView?.();
  }
  function message(text) {
    releaseView();
    rail.replaceChildren();
    const p=document.createElement("p");p.className="panel-status";p.textContent=text;
    panel.replaceChildren(p);
  }
  function draw() {
    if (!window.agl.run || requested) return;
    const v=viewName(),mode=v.split("-")[0];
    releaseView();
    document.body.dataset.view=v;document.title="FAIRY · "+modes[mode];
    document.querySelectorAll("[data-mode]").forEach(b=>{
      if(b.dataset.mode===mode)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");
    });
    rail.replaceChildren();panel.replaceChildren();
    ({farm:window.drawFarm,tools:window.drawWorkflow,library:window.drawLibrary})[mode](v);
  }
  window.navigate=function(view){if(views.has(view)) {if(location.hash==="#"+view) draw(); else location.hash=view;}};
  function options(select,items) {
    select.replaceChildren(...items.map(([value,text])=>new Option(text,value)));
  }
  function versionName(v) {
    const count=v.edits?.length || 1;
    const label=count===1?"Step "+(v.step_id ?? v.edits[0].step_id):count+" steps";
    return "Edit · "+label+" · "+v.id.slice(-6);
  }
  window.noteSavedVersion=function(runId,v) {
    if(requested || runId!==window.agl.runId || window.agl.versions.some(item=>item.id===v.id))return;
    window.agl.versions.push(v);
    versions.add(new Option(versionName(v),v.id));
    versions.disabled=false;
  };
  window.loadRun=async function(id,version="",updateURL=true) {
    const generation=++latest; requested=id;document.body.dataset.loading="true";
    if(dialog.open)dialog.close();
    runs.value=id; versions.disabled=true; document.getElementById("global-editor").disabled=true;
    message("Loading run…");
    if(updateURL){
      const u=new URL(location.href);u.searchParams.set("run",id);
      if(version)u.searchParams.set("version",version);else u.searchParams.delete("version");
      history.pushState(null,"",u);
    }
    try {
      const result=await window.apiJSON("/api/runs/"+encodeURIComponent(id)+(version?"?version="+encodeURIComponent(version):""));
      if(generation!==latest)return;
      Object.assign(window.agl,result,{version,runId:id});
      window.workflowSelectedStep=undefined;
      options(versions,[["","Original run"], ...result.versions.map(v=>[v.id,versionName(v)])]);
      versions.value=version;versions.disabled=!result.versions.length;
      document.getElementById("run-model").textContent=result.run.model||"Recorded run";
      document.getElementById("run-meta").textContent=["L3-mini", result.run.mode ? "Mode "+result.run.mode : null].filter(Boolean).join(" · ");
      document.getElementById("global-editor").disabled=false;
      requested=null;draw();
    } catch(e) {
      if(generation===latest){window.agl.run=null;requested=null;message(e.message);}
    } finally {if(generation===latest)delete document.body.dataset.loading;}
  };
  runs.addEventListener("change",()=>window.loadRun(runs.value));
  versions.addEventListener("change",()=>window.loadRun(runs.value,versions.value));
  document.querySelector(".shell-nav").addEventListener("click",e=>{
    const b=e.target.closest("[data-view]");if(b)window.navigate(b.dataset.view);
  });
  document.getElementById("global-editor").addEventListener("click",()=>window.openEditor());
  window.addEventListener("hashchange",draw);
  window.addEventListener("popstate",()=>{
    const query=params(),id=query.get("run")||runs.options[0]?.value,v=query.get("version")||"";
    if(id && (window.agl.runId!==id||window.agl.version!==v) && requested!==id)window.loadRun(id,v,false);
  });
  async function start(){
    message("Loading scenarios…");
    const config=await window.apiJSON("/api/runs");
    window.agl.deepseek=config.deepseek;
    options(runs,config.runs.map(r=>[r.id,r.title]));
    const id=params().get("run")||config.runs[0]?.id;
    if(!id)throw Error("No indexed runs. Build the run index to continue.");
    await window.loadRun(id,params().get("version")||"",false);
  }
  start().catch(e=>message(e.message));
})();
