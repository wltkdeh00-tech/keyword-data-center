import fs from 'node:fs/promises';import path from 'node:path';import {pathToFileURL} from 'node:url';import {chromium} from 'playwright';
const dir=process.argv[2]||'output',data=JSON.parse(await fs.readFile(path.join(dir,'render-manifest.json'),'utf8')),browser=await chromium.launch({headless:true,args:['--no-sandbox']}),checks=[];
try{for(const s of data.samples){for(const width of [360,390,430,960]){
 const page=await browser.newPage({viewport:{width,height:900},deviceScaleFactor:2});
 await page.route('**/*',r=>/^file:|^data:/.test(r.request().url())?r.continue():r.abort());
 await page.goto(pathToFileURL(path.resolve(dir,s.html)).href);await page.evaluate(()=>document.fonts.ready);
 const result=await page.evaluate(({labels,title,note,values})=>{
  const a=document.querySelector('.graphic'),rect=a.getBoundingClientRect(),text=a.innerText;
  const clipping=[...a.querySelectorAll('h1,h2,p,li,.data-row,footer')].filter(x=>x.getClientRects().length&&x.scrollWidth>x.clientWidth+2).map(x=>x.innerText);
  const image=document.querySelector('.antv-image');const imageVisible=image&&image.getBoundingClientRect().width>0;const imageOK=!imageVisible||(image.complete&&image.naturalWidth>0&&image.naturalHeight>0);const visibleSvg=[...a.querySelectorAll('svg')].filter(x=>x.getBoundingClientRect().width>0).map(x=>x.textContent).join(' ');
  return {document_width:document.documentElement.scrollWidth,viewport:innerWidth,graphic_width:rect.width,font:getComputedStyle(a).fontFamily,title_visible:text.includes(title),source_visible:text.includes(note),labels_visible:labels.every(l=>text.includes(l)||visibleSvg.includes(l)||(imageVisible&&imageOK&&image.alt.includes(l))),image_ok:imageOK,values_visible:values.filter(v=>v!==null).every(v=>text.includes(String(v))),clipping}
 },s);
 result.pass=result.document_width<=width+1&&result.title_visible&&result.source_visible&&result.labels_visible&&result.values_visible&&result.clipping.length===0&&result.image_ok;
 checks.push({id:s.id,width,...result});if(width===390||width===960)await page.locator('.graphic').screenshot({path:path.join(dir,s.id+'-'+width+'.png')});await page.close();
}}}finally{await browser.close()}
const report={schema:1,passed:checks.every(c=>c.pass),checks};await fs.writeFile(path.join(dir,'visual-audit.json'),JSON.stringify(report,null,2));if(!report.passed)throw Error('visual layout gate failed');
