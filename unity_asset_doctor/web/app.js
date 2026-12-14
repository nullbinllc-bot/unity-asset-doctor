"use strict";
const $ = id => document.getElementById(id);
const state = {config:null, report:null, previous:null, history:[], reviewed:new Set(), baseline:new Set(), baselineName:"", page:0, selected:null, scanning:false};
const pageSize = 50;
const key = f => JSON.stringify([f.path, f.line, f.rule, f.severity, f.message]);
const help = {
  "missing-meta":"Restore the original .meta from version control when possible. Generating a replacement can change the asset GUID and break existing references.",
  "orphan-meta":"Check whether the asset was moved or deleted intentionally. Restore the asset and its metadata together before deciding whether this metadata is obsolete.",
  "duplicate-guid":"Find which copy owns the original GUID. Re-import an intentional duplicate in Unity and update its references. Do not blindly replace GUIDs in serialized files.",
  "invalid-meta":"Compare this metadata with its last working revision. Restore the original GUID and resolve any merge conflict before re-importing.",
  "unresolved-guid":"Check whether this GUID belongs to a package absent from the scan. For a project asset, restore its original metadata. Use CLI --reference-root for resolved package directories.",
  "merge-conflict":"Open this file in your merge tool, resolve both sides, and remove the conflict markers. Verify the result in Unity.",
  "large-texture":"Review the texture's target platform import settings in Unity. Set an appropriate maximum size and compression for its actual use.",
  "invalid-png-header":"Verify that this file is a valid PNG and not a Git LFS pointer or incomplete checkout. Restore or re-export it if needed.",
  "unreadable-jpeg-header":"Check whether the image opens correctly and has a standard JPEG header. This reader stops after 1 MiB of metadata and does not decode image data.",
  "lfs-pointer":"Download the real objects using Git LFS, for example with git lfs pull after reviewing your repository's LFS configuration. Then rescan before importing or building.",
  "unscanned-yaml":"This asset exceeds the scanner's 32 MiB parsing limit. Review it in Unity and your merge tool; its references have not been checked."
};
function el(tag, className, text) { const node=document.createElement(tag); if(className)node.className=className; if(text!==undefined)node.textContent=text; return node; }
function toast(text) { $("toast").textContent=text; $("toast").hidden=false; clearTimeout(toast.timer); toast.timer=setTimeout(()=>$("toast").hidden=true,2800); }
function error(text) { $("notice").textContent=text; $("notice").hidden=!text; }
function activeFindings() { return (state.report?.findings||[]).filter(f=>!state.baseline.has(key(f))); }
function showView(name) {
  for(const view of ["workspace","history","settings"]) $(view+"-view").hidden=view!==name;
  document.querySelectorAll("[data-view]").forEach(button=>{const active=button.dataset.view===name;button.classList.toggle("active",active);button.setAttribute("aria-current",active?"page":"false");});
  $("page-title").textContent={workspace:"Project health",history:"Scan history",settings:"Scan settings"}[name];
  $("page-description").textContent={workspace:"Find broken references before they reach your build.",history:"Compare recent checks without leaving your workspace.",settings:"Tune the scan to fit your project."}[name];
}
function filtered() {
  const search=$("search").value.toLowerCase().trim(), severity=$("severity").value, rule=$("rule").value, review=$("review-filter").value;
  const findings=activeFindings().filter(f=>(severity==="all"||f.severity===severity)&&(rule==="all"||f.rule===rule)&&(!search||[f.path,f.rule,f.message].join(" ").toLowerCase().includes(search))&&(review==="all"||(review==="new"?state.previous&&!state.previous.has(key(f)):(review==="reviewed")===state.reviewed.has(key(f)))));
  const sort=$("sort").value;
  return findings.sort((a,b)=> (sort==="severity"?a.severity.localeCompare(b.severity):sort==="rule"?a.rule.localeCompare(b.rule):0)||a.path.localeCompare(b.path)||a.line-b.line);
}
function refreshRules() {
  const previous=$("rule").value;
  $("rule").replaceChildren(new Option("All checks","all"));
  [...new Set(activeFindings().map(f=>f.rule))].sort().forEach(rule=>$("rule").add(new Option(rule,rule)));
  if([...$("rule").options].some(o=>o.value===previous))$("rule").value=previous;
}
function render() {
  const findings=activeFindings(), rows=filtered();
  const errors=findings.filter(f=>f.severity==="error").length;
  $("error-count").textContent=state.report?errors.toLocaleString():"—";
  $("warning-count").textContent=state.report?(findings.length-errors).toLocaleString():"—";
  $("file-count").textContent=state.report?state.report.files.toLocaleString():"—";
  $("review-count").textContent=state.report?findings.filter(f=>state.reviewed.has(key(f))).length.toLocaleString():"—";
  $("scan-time").textContent=state.scanning?"Scan in progress…":state.report?`Last scan took ${state.report.seconds??0}s`:"No scan yet";
  $("finding-total").textContent=findings.length.toLocaleString();
  const current=new Set((state.report?.findings||[]).map(key));
  const comparison=state.previous?` ${findings.filter(f=>!state.previous.has(key(f))).length} new / ${[...state.previous].filter(k=>!current.has(k)).length} resolved since preceding scan.`:"";
  $("results-caption").textContent=state.report?`${rows.length.toLocaleString()} matching findings${state.baselineName?`; ${(state.report.findings.length-findings.length).toLocaleString()} hidden by baseline`:""}.${comparison} Select a row to review.`:"Start a scan to inspect your workspace.";
  $("review-filter").querySelector('[value="new"]').disabled=!state.previous;
  $("reset-filters").hidden=!$("search").value&&$("severity").value==="all"&&$("rule").value==="all"&&$("review-filter").value==="all"&&$("sort").value==="severity";
  $("export-json").disabled=$("export-md").disabled=!state.report;
  $("baseline-label").textContent=state.baselineName?`Baseline: ${state.baselineName}`:"No baseline loaded";
  $("baseline-settings-label").textContent=state.baselineName?`${state.baselineName} loaded. ${state.baseline.size} known findings.`:"No baseline loaded.";
  $("clear-baseline").disabled=!state.baselineName;
  state.page=Math.min(state.page,Math.max(0,Math.ceil(rows.length/pageSize)-1));
  const tbody=$("findings");tbody.replaceChildren();
  rows.slice(state.page*pageSize,(state.page+1)*pageSize).forEach((f,index)=>{
    const tr=el("tr");tr.dataset.index=String(index);tr.tabIndex=0;tr.setAttribute("aria-label",`${f.severity}: ${f.rule} in ${f.path}, line ${f.line}`);
    tr.classList.toggle("selected",state.selected&&key(state.selected)===key(f));
    const severity=el("td");severity.append(el("span","badge "+f.severity,f.severity==="error"?"● Error":"● Warning"));
    const path=el("td");const filename=f.path.split("/").pop();path.append(el("span","asset-path",filename),el("span","asset-location",`${f.path} : ${f.line}`));
    if(state.reviewed.has(key(f)))path.firstChild.append(el("span","reviewed-tag","✓ Reviewed"));
    tr.append(severity,path,el("td","rule-name",f.rule),el("td","","›"));
    tr.addEventListener("click",()=>selectFinding(f));
    tr.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();selectFinding(f);}});tbody.append(tr);
  });
  $("empty").hidden=rows.length>0;
  if(!rows.length){$("empty").querySelector("h3").textContent=!state.report?"Your next build starts here.":findings.length?"No matching findings.":"No findings at this scan scope.";$("empty").querySelector("p").textContent=!state.report?"Scan the project to check metadata, asset references, merge conflicts, and source texture sizes.":findings.length?"Try another search or reset your filters.":"Keep running Unity build tests. Static checks cover only part of your project's health.";}
  $("empty-scan").hidden=!!state.report;$("empty-scan").disabled=state.scanning||!state.config;
  $("pagination").hidden=!rows.length;$("page-label").textContent=`${state.page*pageSize+1}–${Math.min((state.page+1)*pageSize,rows.length)} of ${rows.length.toLocaleString()}`;
  $("previous").disabled=state.page===0;$("next").disabled=(state.page+1)*pageSize>=rows.length;
}
function selectFinding(f) {
  state.selected=f;$("inspector").hidden=false;
  $("detail-severity").className="badge "+f.severity;$("detail-severity").textContent=f.severity==="error"?"● Error":"● Warning";
  $("detail-rule").textContent=f.rule;$("detail-path").textContent=`${f.path} : ${f.line}`;$("detail-message").textContent=f.message;
  $("detail-help").textContent=help[f.rule]||"Inspect the reported asset in Unity and compare it with version control.";
  $("review-button").textContent=state.reviewed.has(key(f))?"Mark unreviewed":"Mark reviewed";render();
}
async function scanProject() {
  if(state.scanning||!state.config)return;
  const threshold=Number($("texture-size").value);
  if(!Number.isInteger(threshold)||threshold<1||threshold>65536){showView("settings");error("Enter a source texture dimension between 1 and 65536.");return;}
  error("");state.scanning=true;$("scan-button").disabled=true;$("scan-label").textContent="Scanning…";render();
  try{
    const response=await fetch("/api/scan",{method:"POST",headers:{"Content-Type":"application/json","X-Asset-Doctor-Token":state.config.token},body:JSON.stringify({maxTextureSize:threshold,excludes:$("excludes").value.split("\n").map(s=>s.trim()).filter(Boolean)})});
    const data=await response.json();if(!response.ok)throw new Error(data.error||"Scan failed");
    state.previous=state.history.length?new Set(state.history[0].report.findings.map(key)):null;
    state.report=data;state.page=0;state.selected=null;$("inspector").hidden=true;
    state.history.unshift({report:data,time:new Date(),previous:state.previous});state.history=state.history.slice(0,5);renderHistory();refreshRules();showView("workspace");
    toast(`Checked ${data.files.toLocaleString()} files in ${data.seconds}s`);
  }catch(e){error(e.message+". Check the project or restart the local server, then retry.");}
  finally{state.scanning=false;$("scan-button").disabled=false;$("scan-label").textContent="Scan project";render();}
}
function renderHistory(){
  $("history-count").textContent=state.history.length;$("history-list").replaceChildren();
  if(!state.history.length)$("history-list").append(el("p","", "No scans yet. Run a scan from the workspace to start a history."));
  state.history.forEach((entry,i)=>{const button=el("button","history-row");const title=el("span","",entry.time.toLocaleTimeString());title.append(el("small","",`${entry.report.files.toLocaleString()} files checked in ${entry.report.seconds}s`));const errors=entry.report.findings.filter(f=>f.severity==="error").length;button.append(title,el("span","",`${errors} errors / ${entry.report.findings.length-errors} warnings${i===0?" / Latest":""}`));button.onclick=()=>{state.report=entry.report;state.previous=entry.previous;state.page=0;state.selected=null;$("inspector").hidden=true;if(!state.previous&&$("review-filter").value==="new")$("review-filter").value="all";refreshRules();render();showView("workspace");};$("history-list").append(button);});
}
function download(name,text,type){const url=URL.createObjectURL(new Blob([text],{type}));const anchor=el("a");anchor.href=url;anchor.download=name;document.body.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function markdownCell(value){return String(value).replaceAll("\\","\\\\").replaceAll("[","\\[").replaceAll("]","\\]").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll("|","&#124;").replaceAll("`","&#96;").replaceAll(/[\r\n]/g," ");}
$("export-json").onclick=()=>download("asset-doctor-report.json",JSON.stringify({...state.report,findings:activeFindings()},null,2),"application/json");
$("export-md").onclick=()=>{const rows=activeFindings();const text=["# Unity Asset Doctor report","",`${state.report.files} files checked. ${rows.length} findings after baseline filtering.`,"","| Path | Line | Severity | Rule | Message |","| --- | ---: | --- | --- | --- |",...rows.map(f=>"| "+[f.path,f.line,f.severity,f.rule,f.message].map(markdownCell).join(" | ")+" |")].join("\n");download("asset-doctor-report.md",text,"text/markdown");};
$("baseline-file").onchange=async e=>{const file=e.target.files[0];if(!file)return;try{if(file.size>16*1024*1024)throw new Error("Baseline exceeds 16 MiB");const data=JSON.parse(await file.text());if(data.schema_version!==1||!Array.isArray(data.findings)||data.findings.some(f=>!f||!["path","rule","severity","message"].every(k=>typeof f[k]==="string")||!Number.isInteger(f.line)||f.line<1))throw new Error("Choose a schema_version 1 JSON report");state.baseline=new Set(data.findings.map(key));state.baselineName=file.name;state.page=0;state.selected=null;$("inspector").hidden=true;refreshRules();render();error("");toast("Baseline loaded");}catch(e){error(e.message);}finally{e.target.value="";}};
$("clear-baseline").onclick=()=>{state.baseline.clear();state.baselineName="";refreshRules();render();toast("Baseline cleared");};
$("save-settings").onclick=()=>{const size=Number($("texture-size").value);if(!Number.isInteger(size)||size<1||size>65536){error("Texture dimension must be between 1 and 65536.");return;}error("");$("settings-status").textContent="Ready for your next scan";toast("Settings applied");};
$("scan-button").onclick=$("empty-scan").onclick=scanProject;
document.querySelectorAll("[data-view]").forEach(button=>button.onclick=()=>{showView(button.dataset.view);if(button.dataset.view==="history")renderHistory();});
for(const id of ["search","severity","rule","review-filter","sort"])$(id).addEventListener(id==="search"?"input":"change",()=>{state.page=0;render();});
$("reset-filters").onclick=()=>{$("search").value="";$("severity").value=$("rule").value=$("review-filter").value="all";$("sort").value="severity";state.page=0;render();};
$("previous").onclick=()=>{state.page--;render();};$("next").onclick=()=>{state.page++;render();};
$("close-detail").onclick=()=>{state.selected=null;$("inspector").hidden=true;render();};
$("review-button").onclick=()=>{if(!state.selected)return;const k=key(state.selected);if(state.reviewed.has(k))state.reviewed.delete(k);else state.reviewed.add(k);selectFinding(state.selected);};
$("copy-path").onclick=async()=>{try{await navigator.clipboard.writeText(state.selected.path);toast("Path copied");}catch{toast("Copy unavailable. Select the path text to copy it.");}};
document.addEventListener("keydown",e=>{if(e.key==="/"&&!["INPUT","TEXTAREA","SELECT"].includes(document.activeElement.tagName)){e.preventDefault();showView("workspace");$("search").focus();}if(e.key==="Escape")$("close-detail").click();});
(async()=>{try{const response=await fetch("/api/config");if(!response.ok)throw new Error("Unable to connect to the local server");state.config=await response.json();$("project-name").textContent=state.config.name;$("project-path").textContent=state.config.project;$("scan-button").disabled=false;render();}catch(e){error(e.message+". Restart the dashboard and reload this page.");}})();
