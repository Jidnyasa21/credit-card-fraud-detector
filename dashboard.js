'use strict';
const el = id => document.getElementById(id);
const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
const pct = x => (100 * x).toFixed(1) + '%';
function element(tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  return node;
}
function chart(report) {
  const svg = el('chart'), ns = 'http://www.w3.org/2000/svg';
  const x = n => 56 + n * 500, y = n => 255 - n * 230;
  function shape(name, attrs, content) {
    const n = document.createElementNS(ns, name);
    for (const [key, value] of Object.entries(attrs)) n.setAttribute(key, value);
    if (content !== undefined) n.textContent = content;
    svg.append(n);
  }
  for (let i = 0; i <= 5; i++) {
    const n = i / 5;
    shape('line', {x1:x(0), y1:y(n), x2:x(1), y2:y(n), stroke:'#384859'});
    shape('text', {x:46, y:y(n)+5, fill:'#b9c8d6', 'text-anchor':'end','font-size':14}, i*20 + '%');
    shape('text', {x:x(n), y:276, fill:'#b9c8d6', 'text-anchor':'middle','font-size':14}, i*20 + '%');
  }
  shape('text', {x:305,y:301,fill:'#d1deea','text-anchor':'middle','font-size':15}, 'Recall');
  shape('text', {x:13,y:147,fill:'#d1deea','text-anchor':'middle','font-size':15,transform:'rotate(-90 13 147)'}, 'Precision');
  shape('line', {x1:x(0), y1:y(report.metrics.prevalence), x2:x(1), y2:y(report.metrics.prevalence), stroke:'#aab9c8','stroke-dasharray':'5 5'});
  for (const [rows,color] of [[report.amount_pr,'#d8b5fc'],[report.model_pr,'#97efc6']]) {
    // Plot every tie-collapsed PR step, not a visually resampled approximation.
    let lastR=0;
    let path='M '+x(0)+' '+y(1);
    for (const {r,p} of rows) {
      path+=' V '+y(p).toFixed(2)+' H '+x(r).toFixed(2);
      lastR=r;
    }
    if (lastR<1) path+=' H '+x(1);
    shape('path',{d:path,fill:'none',stroke:color,'stroke-width':2,'vector-effect':'non-scaling-stroke'});
  }
}
function dashboard(report) {
  el('ap').textContent = report.metrics.average_precision.toFixed(3);
  el('baseline').textContent = report.metrics.amount_baseline.toFixed(3);
  el('prevalence').textContent = pct(report.metrics.prevalence);
  const test = report.splits[2];
  el('testcount').textContent = test.fraud + ' fraud labels / ' + test.n.toLocaleString() + ' transactions';
  for (const split of report.splits) {
    el('splits').append(element('li', split.name + ': days ' + split.start + '–' + split.end + ', ' + split.n.toLocaleString() + ' transactions (' + split.fraud + ' fraud labels).'));
  }
  chart(report);
  const policies = el('policy');
  for (const [i,p] of report.policies.entries()) {
    const o = element('option', p.name); o.value = i; policies.append(o);
  }
  policies.value = report.initial_policy;
  let count, running = null, selectedId = null;
  const current = () => report.policies[Number(policies.value)];
  function showDetails(event) {
    selectedId = event.id;
    const detail = el('detail');
    detail.hidden = false;
    detail.replaceChildren(element('strong', event.id + ' · ' + (event.score >= current().threshold ? 'Queued for review' : 'Not queued')));
    detail.append(element('p', (event.online ? 'Online purchase' : 'In-person purchase') + ' · ' + (event.new_device ? 'new device' : 'known device') + ' · ' + event.velocity + ' recent transactions · account age ' + event.age + ' days · ' + event.distance + ' km from previous purchase.'));
  }
  function render() {
    const policy = current(), t = policy.test;
    const metrics = [['Test precision',pct(t.precision)],['Test recall',pct(t.recall)],['Test alerts',t.alerts+' / '+t.n+' ('+pct(t.alert_rate)+')'],['Validation share flagged',pct(policy.validation.alert_rate)],['True / false alerts',t.tp+' / '+t.fp],['Missed fraud cases',String(t.fn)]];
    el('policy-result').replaceChildren(...metrics.map(([caption,value])=>{
      const card=element('div'); card.append(element('strong',value),element('span',caption));return card;
    }));
    const rows = report.events.slice(0,count).reverse().filter(e=>!el('only').checked||e.score>=policy.threshold);
    el('replay-count').textContent = count+' of '+report.events.length+' sample transactions revealed · '+rows.length+' shown';
    const body=el('events'); body.replaceChildren();
    for(const event of rows) {
      const flagged=event.score>=policy.threshold;
      const tr=element('tr'), cell=element('td'), button=element('button',event.id);
      button.type='button'; button.addEventListener('click',()=>showDetails(event)); cell.append(button);tr.append(cell);
      for (const [str,cls] of [[event.day],[money.format(event.amount)],[pct(event.score)],[flagged?'Review':'Not queued',flagged?'flag':''],[event.fraud?'Fraud':'Legitimate']]) tr.append(element('td',str,cls));
      body.append(tr);
    }
    if(!rows.length) {const tr=element('tr'), td=element('td','No flagged transactions in this part of the replay.');td.colSpan=6;tr.append(td);body.append(tr);}
    const selected=rows.find(e=>e.id===selectedId);
    if(selected) showDetails(selected);else el('detail').hidden=true;
    el('next').disabled = count >= report.events.length;
  }
  function stop() {
    if(running!==null) clearInterval(running);
    running=null; el('play').textContent='Play replay';
  }
  function next(n) {count=Math.min(report.events.length,count+n);render();if(count===report.events.length)stop();}
  el('next').addEventListener('click',()=>next(10));
  el('play').addEventListener('click',()=>{
    if(running!==null){stop();return;}
    if(count===report.events.length)count=0;
    el('play').textContent='Pause replay';running=setInterval(()=>next(5),900); next(5);
  });
  el('reset').addEventListener('click',()=>{stop();count=10;selectedId=null;render();});
  el('only').addEventListener('change',render); policies.addEventListener('change',render);
  count=10; render();el('load').hidden=true; el('dashboard').hidden=false;
}
fetch('/api/report').then(r=>{if(!r.ok)throw new Error('Report could not load');return r.json();})
.then(dashboard).catch(()=>{el('load').textContent='Could not load the model report. Start the app with Python, then refresh this page.';});
