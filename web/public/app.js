'use strict';
const $ = (id) => document.getElementById(id);
const choices = {same: 'Ugyanaz a nyugta', changed: 'Új azonosító', missing: 'Eltűnt szavazat'};
const history = [];
const keyName = 'torespont.ballot.v1';
let ballot = null;
try { ballot = JSON.parse(localStorage.getItem(keyName)); } catch { /* Session-only mode. */ }
if (!ballot || !choices[ballot.choice] || typeof ballot.id !== 'string') ballot = null;

function persist(value) {
  ballot = value;
  try { localStorage.setItem(keyName, JSON.stringify(value)); } catch { /* Available in this tab. */ }
}
function newId() {
  if (crypto.randomUUID) return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
  return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-');
}
async function api(path, options = {}) {
  const response = await fetch('/api/' + path, {...options, cache:'no-store', signal:AbortSignal.timeout(8000)});
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || 'Sikertelen kérés.'), {status:response.status});
  return data;
}
const short = id => id.slice(0,8);
const task = (slot,id) => 'API ' + slot + ' / ' + short(id);
function showReceipt(receipt, reader) {
  $('vote').hidden = true;
  $('receipt').hidden = false;
  $('receipt-id').textContent = receipt.id;
  $('writer').textContent = task(receipt.slot, receipt.writer);
  $('saved').textContent = new Date(receipt.saved_at).toLocaleString('hu-HU');
  if (reader) $('reader').textContent = task(reader.slot, reader.id);
}
async function readReceipt(silent = false) {
  if (!ballot) return;
  $('read').disabled = true;
  try {
    const {receipt, instance} = await api('receipts/' + ballot.id);
    showReceipt(receipt, instance);
    $('feedback').textContent = silent ? '' : 'Az adatbázis visszaadta ugyanezt a nyugtát.';
  } catch (e) {
    if (!silent || e.status !== 404) $('feedback').textContent = 'A nyugta most nem olvasható. Próbáld újra.';
  } finally { $('read').disabled = false; }
}
$('read').onclick = () => readReceipt();
function lockChoice() {
  for (const radio of $('vote').elements.choice) {
    radio.checked = radio.value === ballot.choice;
    radio.disabled = true;
  }
}
$('vote').onsubmit = async (event) => {
  event.preventDefault();
  if (!ballot) persist({id:newId(), choice:$('vote').elements.choice.value});
  lockChoice();
  $('submit').disabled = true;
  try {
    const {receipt} = await api('votes', {method:'POST', headers:{
      'Content-Type':'application/json', 'Idempotency-Key':ballot.id
    }, body:JSON.stringify({choice:ballot.choice})});
    showReceipt(receipt);
    $('feedback').textContent = 'Szavazat rögzítve.';
    refreshState();
  } catch { $('feedback').textContent = 'A mentés nem igazolható. Ismételd meg ugyanezzel a kulccsal.'; }
  finally { $('submit').disabled = false; }
};
if (ballot) { lockChoice(); readReceipt(true); }

for (const [key, name] of Object.entries(choices)) {
  const box = document.createElement('div');
  box.className = 'result';
  const line = document.createElement('div'); line.className = 'result-top';
  const label = document.createElement('span'); label.textContent = name;
  const count = document.createElement('b'); count.id = 'count-' + key; count.textContent = '—';
  const bar = document.createElement('progress'); bar.max = 100; bar.value = 0; bar.id = 'bar-' + key;
  bar.setAttribute('aria-label',name);
  line.append(label,count); box.append(line,bar); $('results').append(box);
}
let latestStateCall = 0;
async function refreshState() {
  const number = ++latestStateCall;
  try {
    const data = await api('state');
    if (number !== latestStateCall) return;
    $('total').textContent = data.total + ' szavazat';
    for (const k of Object.keys(choices)) {
      const n = data.counts[k], percent = data.total ? Math.round(100*n/data.total) : 0;
      $('count-' + k).textContent = n + ' · ' + percent + '%';
      $('bar-' + k).value = percent;
    }
    $('store-status').textContent = 'Adatbázisból frissítve · ' + new Date().toLocaleTimeString('hu-HU');
  } catch { if (number === latestStateCall) $('store-status').textContent = 'Az adatbázis nem elérhető. A kijelzett értékek elavulhatnak.'; }
}
function draw() {
  const el = $('trace'), ratio = window.devicePixelRatio || 1;
  const w = el.clientWidth, h = el.clientHeight;
  el.width = w*ratio; el.height = h*ratio;
  const c = el.getContext('2d'); c.scale(ratio,ratio);
  const times = history.filter(s=>s.ok).map(s=>s.ms);
  const top = Math.max(10,Math.ceil(Math.max(0,...times)/10)*10);
  $('scale').textContent = '0–' + top + ' ms';
  c.strokeStyle='#36554b'; c.lineWidth=1; c.beginPath();
  for (let i=0;i<=4;i++){const y=4+(h-8)*i/4;c.moveTo(0,y);c.lineTo(w,y);}
  for (let i=0;i<=10;i++){const x=w*i/10;c.moveTo(x,4);c.lineTo(x,h-4);} c.stroke();
  let last = null;
  history.forEach((s,i)=>{
    const x=3+(60-history.length+i)*(w-6)/59;
    if (!s.ok) {
      c.strokeStyle='#ffad98';c.lineWidth=2;c.beginPath();c.moveTo(x-3,h-9);c.lineTo(x+3,h-3);
      c.moveTo(x+3,h-9);c.lineTo(x-3,h-3);c.stroke(); last=null;return;
    }
    const y=h-5-(h-10)*s.ms/top;
    if(last){c.strokeStyle='#c8fa83';c.lineWidth=2;c.beginPath();c.moveTo(last.x,last.y);c.lineTo(x,y);c.stroke();}
    c.fillStyle='#c8fa83';c.beginPath();c.arc(x,y,2,0,Math.PI*2);c.fill();last={x,y};
  });
}
function showSamples() {
  const ok = history.filter(s=>s.ok), last=history.at(-1);
  const times=ok.map(s=>s.ms).sort((a,b)=>a-b);
  const byTask = new Map();
  for(const s of ok) {
    const row = byTask.get(s.instance.id) || {instance:s.instance,n:0};
    row.n++; byTask.set(s.instance.id,row);
  }
  $('latency').textContent=last.ok?last.ms:'—';
  $('status').textContent=last.ok?'API elérhető':'Kérési hiba';
  $('status').dataset.up=last.ok?'yes':'no';
  $('failures').textContent=history.length-ok.length;
  $('instances').textContent=byTask.size;
  $('p95').textContent=times.length ? times[Math.ceil(times.length*.95)-1]+' ms' : '—';
  $('replicas').replaceChildren(...Array.from(byTask.values()).sort((a,b)=>a.instance.slot.localeCompare(b.instance.slot)).map(r=>{
    const el=document.createElement('span'); el.textContent=task(r.instance.slot,r.instance.id)+' ×'+r.n;return el;
  }));
  draw();
}
async function poll() {
  const start=performance.now();
  try {const data=await api('probe');history.push({ok:true,ms:Math.round(performance.now()-start),instance:data.instance});}
  catch {history.push({ok:false});}
  if(history.length>60) history.shift();
  showSamples();
  setTimeout(poll,Math.max(0,1000-(performance.now()-start)));
}
window.addEventListener('resize',draw);
async function pollState(){await refreshState();setTimeout(pollState,3000);}
poll();pollState();
