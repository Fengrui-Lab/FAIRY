(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const dialog = byId("editor-dialog"), scope = byId("edit-scope"), picker = byId("edit-step");
  const success = byId("edit-success"), prompt = byId("edit-instruction"), tbody = byId("edit-rows");
  const ask = byId("ask-model"), apply = byId("apply-edit"), status = byId("editor-status");
  const plant = "TractorApp__plant_seeds", replant = "TractorApp__replant_seeds";
  const editable = {
    [plant]: ["seed_spacing_cm", "depth_cm"],
    [replant]: ["spacing_cm", "depth_cm"],
    TractorApp__form_ridges: ["ridge_width_m"]
  };
  const fields = {
    seed_spacing_cm: ["Spacing","cm"], spacing_cm: ["Spacing","cm"],
    depth_cm: ["Depth","cm"], ridge_width_m: ["Width","m"]
  };
  let steps = [], selected = [], custom = new Set();
  let proposal, ticket = 0, requesting = false, replaying = false;

  function notify(text, error=false) {
    status.textContent = text;
    status.dataset.error = String(error);
  }

  function candidates() {
    if (scope.value === "single") return steps.filter(s => s.index === Number(picker.value));
    return steps.filter(s => (!success.checked || !s.error) &&
      (scope.value === "custom" || s.tool === plant || (scope.value === "both" && s.tool === replant)));
  }

  function controls() {
    scope.disabled = replaying || !steps.length;
    picker.disabled = replaying || !steps.length;
    success.disabled = replaying;
    prompt.disabled = replaying || !window.agl.deepseek.configured || !steps.length;
    ask.disabled = prompt.disabled || requesting || !selected.length || !prompt.value.trim();
    apply.disabled = replaying || !proposal;
    byId("edit-select-all").disabled = replaying;
    byId("edit-clear").disabled = replaying;
  }

  function rowFor(step, change) {
    const row = document.createElement("tr");
    row.dataset.step = step.index;
    const idCell = row.insertCell();
    if (scope.value === "custom") {
      const label = document.createElement("label"), box = document.createElement("input");
      box.type = "checkbox";
      box.dataset.step = step.index;
      box.checked = custom.has(step.index);
      box.disabled = replaying;
      box.setAttribute("aria-label","Select step "+step.index);
      label.append(box, String(step.index)); idCell.append(label);
    } else idCell.textContent = step.index;
    const tool = row.insertCell(), name = document.createElement("code");
    name.textContent = step.tool.split("__")[1]; name.title = step.tool; tool.append(name);
    if (step.input.start_ridge != null) {
      const ridges = document.createElement("small");
      ridges.textContent = "Ridges "+step.input.start_ridge+"–"+step.input.end_ridge;
      tool.append(ridges);
    }
    const recorded = document.createElement("span");
    recorded.className = step.error ? "edit-tool-error" : "edit-tool-ok";
    recorded.textContent = step.error ? "Tool error" : "Executed";
    row.insertCell().append(recorded);
    const params = row.insertCell();
    for (const key of editable[step.tool]) {
      if (!Object.hasOwn(step.input,key)) continue;
      const [label,unit] = fields[key], line = document.createElement("div");
      const changing = change && Object.hasOwn(change.changes,key);
      const before = changing ? change.before[key] : step.input[key];
      line.append(label+" "+before+" "+unit);
      if (changing) {
        const next = document.createElement("strong");
        next.textContent = " → "+change.changes[key]+" "+unit;
        line.append(next);
      }
      params.append(line);
    }
    return row;
  }

  function renderSteps() {
    const list = candidates();
    selected = scope.value === "custom" ? list.filter(s => custom.has(s.index)) : list;
    byId("edit-single-picker").hidden = scope.value !== "single";
    byId("edit-success-filter").hidden = scope.value === "single";
    byId("edit-select-buttons").hidden = scope.value !== "custom";
    byId("edit-count").textContent = selected.length+(selected.length===1 ? " step selected" : " steps selected");
    const changes = new Map((proposal?.edits || []).map(e => [e.step_id,e]));
    tbody.replaceChildren(...list.map(step => rowFor(step,changes.get(step.index))));
    controls();
  }

  function invalidate() {
    ticket++;
    proposal = null; requesting = false;
    byId("editor-details").hidden = true;
    byId("editor-payload").textContent = "";
    notify("");
  }

  function selectionChanged() {
    invalidate();
    renderSteps();
  }

  window.openEditor = function() {
    const {run,deepseek,version} = window.agl;
    if (!run) return;
    steps = run.agent.filter(s => editable[s.tool]?.some(key => Object.hasOwn(s.input,key)));
    const view = document.body.dataset.view;
    const current = view.startsWith("tools-") ? window.workflowSelectedStep :
      view.startsWith("farm-") ? window.agl.farmStep : null;
    const first = steps.find(s => s.index === current) || steps.find(s => !s.error && s.tool === plant) || steps[0];
    picker.replaceChildren(...steps.map(s => new Option("Step "+s.index+" · "+s.tool.split("__")[1],s.index)));
    if (first) picker.value = String(first.index);
    scope.value = "single"; success.checked = false; custom = new Set(first ? [first.index] : []);
    prompt.value = ""; prompt.placeholder = "Set the seed spacing at this step to 7.9 cm.";
    replaying = false;
    byId("editor-context").textContent = run.title+" · "+(version ? "Edited version" : "Original run");
    byId("model-note").textContent = deepseek.configured ?
      "DeepSeek receives your instruction and the selected tool calls and inputs." :
      "A valid DeepSeek API key is required. Restart gui_demo_AGL/start.sh and enter your key when prompted.";
    byId("editor-details").open = false;
    selectionChanged();
    if (!steps.length) notify("This workflow has no editable agronomic steps.");
    if (!dialog.open) dialog.showModal();
    tbody.closest(".edit-scroll").scrollTop = 0;
  };

  scope.addEventListener("change", () => {
    if (scope.value === "custom") custom = new Set(selected.map(s => s.index));
    prompt.placeholder = scope.value === "single" ? "Set the seed spacing at this step to 7.9 cm." :
      "Set the seed spacing to 7.9 cm for each selected planting call.";
    selectionChanged();
    tbody.closest(".edit-scroll").scrollTop = 0;
  });
  picker.addEventListener("change", selectionChanged);
  success.addEventListener("change", selectionChanged);
  tbody.addEventListener("change", e => {
    const box = e.target.closest("input[data-step]");
    if (!box) return;
    const id = Number(box.dataset.step);
    if (box.checked) custom.add(id); else custom.delete(id);
    selectionChanged();
    tbody.querySelector('input[data-step="'+id+'"]')?.focus({preventScroll:true});
  });
  byId("edit-select-all").onclick = () => {custom = new Set(candidates().map(s => s.index)); selectionChanged();};
  byId("edit-clear").onclick = () => {custom.clear(); selectionChanged();};
  prompt.oninput = () => {const hadProposal = !!proposal; invalidate(); if (hadProposal) renderSteps(); else controls();};

  ask.onclick = async () => {
    if (ask.disabled) return;
    invalidate();
    const generation = ticket;
    requesting = true; renderSteps(); notify("Requesting a DeepSeek proposal…");
    try {
      const result = await window.apiJSON("/api/runs/"+window.agl.runId+"/proposals",{
        parent_id: window.agl.version || null, step_ids: selected.map(s => s.index), instruction: prompt.value.trim()
      });
      if (ticket !== generation) return;
      proposal = result;
      renderSteps();
      const edits = result.edits.map(({step_id,tool_name,changes}) => ({step_id,tool_name,changes}));
      byId("editor-payload").textContent = JSON.stringify({name:"propose_workflow_edit",arguments:{edits}},null,2);
      byId("editor-details").hidden = false;
      notify("Review the proposed values before replay.");
    } catch (err) {if (ticket === generation) notify(err.message,true);}
    finally {if (ticket === generation) {requesting = false; controls();}}
  };
  prompt.onkeydown = e => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {e.preventDefault(); if (!ask.disabled) ask.click();}
  };
  byId("editor-form").onsubmit = async e => {
    e.preventDefault();
    if (apply.disabled) return;
    const {runId,version} = window.agl, generation = ++ticket, confirmed = proposal;
    const path = "/api/runs/"+runId+"/proposals/"+encodeURIComponent(confirmed.proposal_id);
    replaying = true; renderSteps();
    notify("Checking the baseline and replaying the selected edits…");
    try {
      let job = await window.apiJSON(path,{});
      while (job.state === "replaying") {
        await new Promise(resolve => setTimeout(resolve,900));
        job = await window.apiJSON(path);
      }
      if (job.state !== "complete") throw Error(job.error || "Replay did not complete.");
      window.noteSavedVersion(runId,{id:job.version_id,edits:confirmed.edits});
      if (!document.body.dataset.loading && window.agl.runId === runId && window.agl.version === version &&
          (ticket === generation || !dialog.open)) {
        await window.loadRun(runId,job.version_id);
      }
    } catch (err) {if (ticket === generation) notify(err.message,true);}
    finally {if (ticket === generation) {replaying = false; renderSteps();}}
  };
  byId("editor-close").onclick = () => dialog.close();
  dialog.addEventListener("close", () => {ticket++;});
})();
