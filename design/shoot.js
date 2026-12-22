// node shoot.js MOCK_DIR OUT_DIR [a b c]
const {chromium}=require('playwright'),path=require('path');(async()=>{const[,,dir,out,...ds]=process.argv;const b=await chromium.launch();
await Promise.all((ds.length?ds:['a','b','c']).flatMap(d=>['home','contact'].flatMap(m=>[[1440,900],[390,844],[320,640],[430,932]].map(async([w,h])=>{
 const p=await b.newPage({viewport:{width:w,height:h},deviceScaleFactor:2});
 await p.route('http://x/**',r=>r.fulfill({path:path.join(dir,new URL(r.request().url()).pathname)}));
 await p.goto(`http://x/${d}-${m}.html`,{waitUntil:'load'});
 await p.evaluate(async()=>{document.querySelectorAll('img').forEach(i=>i.loading='eager');await document.fonts.ready;await Promise.all([...document.images].map(i=>i.decode().catch(()=>console.log('bad',i.src))))});
 const o=await p.evaluate(()=>{scrollTo(9999,0);const x=scrollX;scrollTo(0,0);return[x,[...document.querySelectorAll('h1,h2,h3,p,li,a,label,input,select,blockquote,strong')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.left>-999&&(r.right>innerWidth+1||r.left<-1)}).map(e=>e.tagName+':'+e.textContent.slice(0,20))]});
 console.log(d,m,w,'sideways',o[0],o[1].slice(0,4).join('|'));
 if(w==1440||w==390){await p.screenshot({path:`${out}/${d}-${m}-${w}-top.png`});await p.screenshot({path:`${out}/${d}-${m}-${w}.png`,fullPage:true})}
 await p.close()}))));await b.close()})()
