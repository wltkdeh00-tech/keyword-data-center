import fs from 'node:fs/promises';import path from 'node:path';import * as echarts from 'echarts';import {renderToString} from '@antv/infographic/ssr';import {validate,markup,palette,esc} from './core.mjs';
const [input,out]=process.argv.slice(2);if(!input||!out)throw Error('usage: node render.mjs specs.json output');
const specs=JSON.parse(await fs.readFile(input,'utf8')),style=await fs.readFile(new URL('./style.css',import.meta.url),'utf8');await fs.mkdir(out,{recursive:true});const records=[];
for(const raw of specs){
 const s=validate(raw);let svg='',engine='custom_html';
 if(s.type==='flow'){
  const syntax='infographic list-row-simple-horizontal-arrow\ndata\n  lists\n'+s.items.map(i=>'    - label '+i.label+'\n      desc '+i.desc).join('\n');
  svg=await renderToString(syntax);engine='antv_infographic';if(!svg.includes('<svg')||!s.items.every(i=>svg.includes(i.label)))throw Error('AntV missing SVG or labels: '+s.id);
 }else if(['bar','donut'].includes(s.type)){
  const chart=echarts.init(null,null,{renderer:'svg',ssr:true,width:720,height:s.type==='bar'?330:350});
  try{
   const common={animation:false,backgroundColor:'#ffffff',color:palette,textStyle:{fontFamily:'Noto Sans CJK KR, sans-serif',fontSize:17,color:'#183344'}};
   const option=s.type==='bar'?{...common,grid:{left:92,right:42,top:34,bottom:48},xAxis:{type:'category',data:s.items.map(i=>i.label),axisLabel:{fontSize:17,color:'#536a76'},axisTick:{show:false},axisLine:{lineStyle:{color:'#b7c6ce'}}},yAxis:{type:'value',min:0,name:s.unit,nameTextStyle:{fontSize:15},axisLabel:{fontSize:15},splitLine:{lineStyle:{color:'#e6edf1'}}},series:[{type:'bar',data:s.items.map((i,n)=>({value:i.value,itemStyle:{color:palette[n],borderRadius:[6,6,0,0]}})),barMaxWidth:100,label:{show:true,position:'top',fontSize:22,fontWeight:'bold',formatter:'{c} '+s.unit}}]}:{...common,legend:{orient:'vertical',right:50,top:'middle',textStyle:{fontSize:17}},series:[{type:'pie',radius:['43%','72%'],center:['34%','50%'],data:s.items.map(i=>({name:i.label,value:i.value})),label:{show:true,position:'inside',formatter:'{d}%',fontSize:18,color:'#fff',fontWeight:'bold'},itemStyle:{borderColor:'#fff',borderWidth:3}}]};
   chart.setOption(option);svg=chart.renderToSVGString();engine='echarts_ssr';
  }finally{chart.dispose()}
  if(!svg.includes('<svg'))throw Error('chart SVG missing');
 }
 svg=svg.replace(/^\s*<\?xml[^>]*\?>/,'');
 let visual=svg,svgFile=null;
 if(svg){
   if(/<script\b|(?:^|[\s<])on[a-z]+\s*=|javascript\s*:/i.test(svg))throw Error('active SVG content: '+s.id);
   // AntV uses foreignObject for labels. Embed as an inert SVG image, not live HTML.
   if(s.type==='flow'){
     visual='<img class="antv-image" alt="'+esc(s.items.map(i=>i.label).join(' → '))+'" src="data:image/svg+xml;base64,'+Buffer.from(svg,'utf8').toString('base64')+'">';
   }else{
     if(/<foreignObject\b/i.test(svg))throw Error('unexpected foreignObject in chart');
     svgFile=s.id+'.svg';await fs.writeFile(path.join(out,svgFile),svg);
   }
 }
 const html='<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; img-src data:; style-src &apos;unsafe-inline&apos;"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+esc(s.title)+'</title><style>'+style+'</style></head><body>'+markup(s,visual)+'</body></html>';
 await fs.writeFile(path.join(out,s.id+'.html'),html);records.push({id:s.id,type:s.type,engine,html:s.id+'.html',svg:svgFile,note:s.note,labels:s.items.map(i=>i.label),values:s.items.map(i=>i.value??null),title:s.title});
}
await fs.writeFile(path.join(out,'render-manifest.json'),JSON.stringify({schema:1,version:'0.1.0',samples:records},null,2));
