export const palette=['#174b68','#21847f','#c28b37','#8795a4','#725e91','#556b58'];
export const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;");
export function validate(s){
 if(!/^[a-z0-9-]+$/.test(s.id)||!['flow','compare','bar','donut'].includes(s.type))throw Error('invalid id/type');
 for(const k of ['title','subtitle','note','tag'])if(typeof s[k]!=='string'||!s[k].trim()||s[k].length>140||/[\r\n]/.test(s[k]))throw Error('invalid '+k);
 if(!Array.isArray(s.items)||s.items.length<2||s.items.length>6)throw Error('invalid items');
 for(const i of s.items){
  if(typeof i.label!=='string'||!i.label.trim()||i.label.length>32||/[\r\n]/.test(i.label))throw Error('invalid label');
  if(['bar','donut'].includes(s.type)&&(!Number.isFinite(i.value)||i.value<0))throw Error('invalid value');
  if(['flow','compare'].includes(s.type)&&(typeof i.desc!=='string'||i.desc.length>90||/[\r\n]/.test(i.desc)))throw Error('invalid desc');
 }
 if(s.type==='compare'&&(s.items.length!==2||s.items.some(i=>!Array.isArray(i.details)||i.details.length!==3||i.details.some(d=>typeof d!=='string'||d.length>80))))throw Error('invalid comparison');
 if(s.type==='donut'&&Math.abs(s.items.reduce((a,i)=>a+i.value,0)-100)>1e-6)throw Error('percent must sum to 100');
 if(s.calculation){const c=s.calculation;if(!Number.isFinite(c.principal)||!Number.isFinite(c.years)||c.rates.length!==s.items.length||s.items.some((i,n)=>Math.abs(i.value-c.principal*c.years*c.rates[n]/100/10000)>1e-6))throw Error('calculation mismatch')}
 return s;
}
export function markup(s,visual){
 const e=esc;
 const rows=s.items.map(i=>'<div class="data-row"><b>'+e(i.label)+'</b><span>'+e(i.value)+' '+e(s.unit)+'</span></div>').join('');
 const compare=s.items.map((i,n)=>'<section class="compare-card"><span class="step-no">0'+(n+1)+'</span><h2>'+e(i.label)+'</h2><p>'+e(i.desc)+'</p><ul>'+((i.details||[]).map(x=>'<li>'+e(x)+'</li>').join(''))+'</ul></section>').join('');
 const flow=s.items.map((i,n)=>'<section class="flow-card"><span class="step-no">0'+(n+1)+'</span><div><h2>'+e(i.label)+'</h2><p>'+e(i.desc)+'</p></div></section>').join('');
 const content=s.type==='compare'?'<div class="comparison">'+compare+'</div>':s.type==='flow'?'<div class="flow-desktop">'+visual+'</div><div class="flow-mobile">'+flow+'</div>':'<div class="chart">'+visual+'</div><div class="data-grid">'+rows+'</div>';
 return '<article class="graphic"><header><div class="eyebrow">'+e(s.tag)+'</div><h1>'+e(s.title)+'</h1><p class="subtitle">'+e(s.subtitle)+'</p></header><main>'+content+'</main><footer><span>NOTE</span> '+e(s.note)+'</footer></article>';
}
