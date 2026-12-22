// Draws the greenery. Every plant is generated here, so there is no stock art or licence to track.
let seed=1;const R=()=>{seed=(seed*16807)%2147483647;return seed/2147483647};
const rr=(a,b)=>a+(b-a)*R(),pick=a=>a[Math.floor(R()*a.length)];
const hsl=(h,s,l,a=1)=>`hsla(${h},${s}%,${l}%,${a})`;
// one leaf from the origin along +x. shape: where the widest point sits (0-1)
function leaf(c,L,W,o){
 const {h,s,l,bend=0,widest=.45,tip=.12,veins=0,gloss=.0,rib=1}=o;
 const y=x=>bend*L*Math.sin(Math.PI*x)*.5;
 const edge=(sg)=>{const p=[];for(let i=0;i<=22;i++){const t=i/22;let w=Math.pow(Math.sin(Math.PI*Math.pow(t,Math.log(.5)/Math.log(widest))),.82);w=w*(1-tip*t*t);p.push([t*L,y(t)+sg*w*W/2])}return p};
 const up=edge(-1),dn=edge(1),mid=up.map((p,i)=>[p[0],y(i/22)]);
 const path=(a,b)=>{c.beginPath();a.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));[...b].reverse().forEach(p=>c.lineTo(...p));c.closePath()};
 let g=c.createLinearGradient(0,-W/2,L,0);g.addColorStop(0,hsl(h,s,l-7));g.addColorStop(.45,hsl(h,s,l+5));g.addColorStop(1,hsl(h+6,s,l+11));path(up,mid);c.fillStyle=g;c.fill();
 g=c.createLinearGradient(0,W/2,L,0);g.addColorStop(0,hsl(h,s+3,l-13));g.addColorStop(.6,hsl(h,s,l-6));g.addColorStop(1,hsl(h+4,s,l+2));path(mid,dn);c.fillStyle=g;c.fill();
 c.save();path(up,dn);c.clip();
 if(veins){c.lineWidth=Math.max(.5,L/260);for(let i=1;i<veins;i++){const t=i/veins,x=t*L*.94,m=y(t);for(const sg of[-1,1]){c.strokeStyle=hsl(h,s-6,l+(sg<0?17:8),.5);c.beginPath();c.moveTo(x,m);c.quadraticCurveTo(x+W*.22,m+sg*W*.2,x+W*.42,m+sg*W*.52);c.stroke()}}}
 if(gloss){g=c.createLinearGradient(0,-W*.42,0,0);g.addColorStop(0,'rgba(255,255,240,0)');g.addColorStop(.5,`rgba(250,255,232,${gloss})`);g.addColorStop(1,'rgba(255,255,240,0)');c.fillStyle=g;c.beginPath();c.ellipse(L*.48,-W*.2+bend*L*.4,L*.34,W*.13,bend*.2,0,7);c.fill()}
 c.restore();
 if(rib){c.strokeStyle=hsl(h-4,s-4,l+24,.85);c.lineWidth=Math.max(.6,W/34);c.beginPath();mid.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));c.stroke()}
}
function curve(p0,p1,p2,t){const u=1-t;return{x:u*u*p0[0]+2*u*t*p1[0]+t*t*p2[0],y:u*u*p0[1]+2*u*t*p1[1]+t*t*p2[1],a:Math.atan2(2*u*(p1[1]-p0[1])+2*t*(p2[1]-p1[1]),2*u*(p1[0]-p0[0])+2*t*(p2[0]-p1[0]))}}
function stem(c,L,B,w,col){const p=[[0,0],[L*.5,B],[L,0]];for(let i=0;i<30;i++){const a=curve(...p,i/30),b=curve(...p,(i+1)/30);c.strokeStyle=col;c.lineCap='round';c.lineWidth=w*(1-i/36);c.beginPath();c.moveTo(a.x,a.y);c.lineTo(b.x,b.y);c.stroke()}return t=>curve(...p,t)}
const at=(c,x,y,a,f)=>{c.save();c.translate(x,y);c.rotate(a);f();c.restore()};
const shade=(c,b,o=.35,dy=3)=>{c.shadowColor=`rgba(8,16,6,${o})`;c.shadowBlur=b;c.shadowOffsetY=dy};
function rosemary(c,L,k=0,sat=30){const P=stem(c,L,rr(-.12,.12)*L,L/85,hsl(62,24,34+k));const n=Math.round(L/7.5);
 for(let i=2;i<=n;i++){const t=i/n,q=P(t);for(const sg of[-1,1]){const len=L*rr(.085,.13)*(1.12-t*.62);at(c,q.x,q.y,q.a+sg*rr(.45,1.0)*(1.1-t*.45),()=>leaf(c,len,len*.145,{h:rr(78,104),s:sat+rr(-6,8),l:rr(24,42)+k,widest:.5,bend:sg*rr(-.22,.05),rib:.4}))}}
 at(c,L,0,0,()=>leaf(c,L*.06,L*.01,{h:84,s:sat,l:44+k,rib:0}))}
function magnolia(c,L,k=0){const P=stem(c,L*.8,rr(-.1,.1)*L,L/60,hsl(34,24,26+k));const n=9;
 for(let i=0;i<n;i++){const t=.14+.86*i/(n-1),q=P(t),sg=i%2?1:-1,len=L*rr(.36,.46);const under=R()<.16;at(c,q.x,q.y,i==n-1?q.a:q.a+sg*rr(.45,1.0),()=>{shade(c,L/40,.45,L/90);leaf(c,len,len*rr(.34,.42),under?{h:29,s:38,l:33+k,bend:rr(-.12,.12),widest:.52,veins:10}:{h:rr(94,114),s:rr(26,36),l:rr(17,25)+k,bend:rr(-.16,.16),widest:.54,veins:11,gloss:.34})})}}
function fern(c,L,k=0){const P=stem(c,L,rr(-.18,.18)*L,L/120,hsl(76,28,34+k));const n=34;const hh=rr(84,104);
 for(let i=2;i<=n;i++){const t=i/n,q=P(t),len=L*.27*Math.min(1,.35+t*3.2)*Math.pow(1-t,.78)+L*.012;for(const sg of[-1,1])at(c,q.x,q.y,q.a+sg*(1.25-t*.5),()=>{const m=Math.max(4,Math.round(len/(L*.017)));for(let j=1;j<=m;j++){const u=j/m;for(const s2 of[-1,1])at(c,u*len*.96,0,s2*1.0,()=>leaf(c,L*.036*(1.15-u*.8)*(1.1-t*.4),L*.017*(1.1-u*.55),{h:hh+rr(-5,5),s:32,l:rr(26,38)+k,rib:0}))}})}}
function euc(c,L,k=0){const P=stem(c,L,rr(-.16,.16)*L,L/120,hsl(24,20,46+k));const n=15;
 for(let i=1;i<=n;i++){const t=i/n,q=P(t);for(const sg of[-1,1]){const len=L*rr(.12,.155)*(1.15-t*.6);at(c,q.x,q.y,q.a+sg*rr(.6,1.25),()=>{shade(c,L/70,.18,L/200);leaf(c,len,len*rr(.72,.9),{h:rr(104,142),s:rr(12,20),l:rr(48,64)+k,widest:.5,tip:.05,veins:6,bend:rr(-.1,.1)})})}}
 }
function willow(c,L,k=0){const P=stem(c,L,rr(-.2,.2)*L,L/130,hsl(70,24,40+k));const n=17;for(let i=1;i<=n;i++){const t=i/n,q=P(t);for(const sg of[-1,1]){const len=L*rr(.17,.23)*(1.1-t*.55);at(c,q.x,q.y,q.a+sg*rr(.4,.85),()=>leaf(c,len,len*.2,{h:rr(82,104),s:rr(26,36),l:rr(34,48)+k,bend:rr(-.2,.2),widest:.44,veins:0}))}}}
const kinds={rosemary,magnolia,fern,euc,willow};
// plants fan out from a root point, darkest at the back
function cluster(c,list){for(const[k,x,y,deg,L,dk,blur]of list){const o=document.createElement('canvas');o.width=c.canvas.width;o.height=c.canvas.height;const d=o.getContext('2d');at(d,x,y,deg*Math.PI/180,()=>kinds[k](d,L,dk||0));c.save();if(blur)c.filter=`blur(${blur}px)`;shade(c,22,.42,9);c.drawImage(o,0,0);c.restore()}}
// ---- engraved ink plate: outline, half-side hatching, no fills
function inkLeaf(c,L,W,o={}){const{bend=0,widest=.5,ink='#16210f',hatch=1,paper='#fff'}=o;const y=x=>bend*L*Math.sin(Math.PI*x)*.5;const w=t=>Math.pow(Math.max(0,Math.sin(Math.PI*Math.pow(t,Math.log(.5)/Math.log(widest)))),.85)*W/2;
 const N=40,pt=(t,s)=>[t*L,y(t)+s*w(t)];c.beginPath();for(let i=0;i<=N;i++)c.lineTo(...pt(i/N,-1));for(let i=N;i>=0;i--)c.lineTo(...pt(i/N,1));c.closePath();if(paper){c.fillStyle=paper;c.fill()}c.strokeStyle=ink;c.lineWidth=L>70?1.7:1.15;c.stroke();if(paper&&paper!='#2f4423'){c.beginPath();for(let i=0;i<=N;i++)c.lineTo(i/N*L,y(i/N));for(let i=N;i>=0;i--)c.lineTo(...pt(i/N,1));c.closePath();c.fillStyle='rgba(38,72,24,.42)';c.fill()}
 c.beginPath();for(let i=0;i<=N;i++)c.lineTo(i/N*L,y(i/N));c.lineWidth=L>70?1.5:.9;c.stroke();
 if(hatch){const n=Math.round(L/4.2);for(let i=2;i<n-1;i++){const t=i/n;for(const s of[-1,1]){const reach=s>0?rr(.82,1):(i%4==0?.95:rr(.15,.42));c.lineWidth=s>0?.95:.7;c.beginPath();const d=.075*W/L*3;for(let j=0;j<=8;j++){const u=j/8*reach,tt=Math.min(.995,t+u*d*.9);c.lineTo(tt*L,y(tt)+s*w(tt)*u)}c.stroke()}}}}
function inkMagnolia(c,L,ink,paper){const P=stem(c,L*.84,L*.07,L/95,ink);const n=11;for(let i=0;i<n;i++){const t=.1+.9*i/(n-1),q=P(t),sg=i%2?1:-1,len=L*rr(.25,.33);at(c,q.x,q.y,i==n-1?q.a:q.a+sg*rr(.55,.95),()=>inkLeaf(c,len,len*.38,{bend:sg*rr(-.18,.12),widest:.54,ink,paper}))}}
function inkRosemary(c,L,ink,paper){const P=stem(c,L,L*.08,L/130,ink);const n=Math.round(L/11);for(let i=2;i<=n;i++){const t=i/n,q=P(t);for(const sg of[-1,1]){const len=L*rr(.085,.125)*(1.15-t*.6);at(c,q.x,q.y,q.a+sg*rr(.5,1.0),()=>inkLeaf(c,len,len*.17,{bend:sg*rr(-.25,.02),ink,paper,hatch:0}))}}}
const art={
 // A: lush, forest palette
 'a-left':[900,1200,c=>{seed=77;cluster(c,[['fern',-30,900,-62,900,-14,3],['fern',-60,1000,-22,860,-13,3],['magnolia',-40,1120,-48,760,-3,1],['willow',40,1240,-72,840,-9,1],['fern',-40,1080,-40,800,-5],['magnolia',-60,1010,-78,620,2],['magnolia',120,1230,-30,600,3],['rosemary',-10,1190,-55,820,6],['rosemary',160,1240,-18,640,9],['rosemary',-20,960,-84,600,5]])}],
 'a-right':[900,1000,c=>{seed=4242;cluster(c,[['fern',930,60,150,820,-14,3],['fern',800,-50,112,760,-13,3],['willow',930,-20,136,800,-8,1],['magnolia',940,150,165,620,-2],['fern',900,20,126,700,-4],['magnolia',760,-50,108,560,2],['magnolia',930,30,138,560,4],['rosemary',950,120,148,740,8],['rosemary',820,-30,100,620,6]])}],
 'a-hedge':[2000,420,c=>{seed=909;const l=[];for(let i=0;i<30;i++)l.push([pick(['fern','willow','fern']),rr(-60,2060),450,-90+rr(-42,42),rr(250,390),-14,1.5]);for(let i=0;i<20;i++)l.push([pick(['magnolia','fern','willow']),i*105+rr(-40,40),460,-90+rr(-40,40),rr(230,340),-3]);for(let i=0;i<20;i++)l.push([pick(['rosemary','magnolia','rosemary']),i*105+rr(-50,50),470,-90+rr(-38,38),rr(220,330),6]);cluster(c,l)}],
 // B: engraved plates
 'b-plate':[900,1500,c=>{seed=31;at(c,250,1480,-Math.PI*.44,()=>inkMagnolia(c,1330,'#14240c','#9fbb74'))}],
 'b-sprig':[420,900,c=>{seed=12;at(c,120,885,-Math.PI*.43,()=>inkRosemary(c,860,'#14240c','#8fae62'))}],
 'b-plate-pale':[900,1500,c=>{seed=31;at(c,250,1480,-Math.PI*.44,()=>inkMagnolia(c,1330,'#dfe6c4','#2f4423'))}],
 // C: garden party garland, wreath and corner
 'c-garland':[2000,460,c=>{seed=555;const l=[];const y=x=>40+230*Math.pow(Math.sin(Math.PI*((x/1000)%1)),.9);for(let p=0;p<3;p++)for(let i=0;i<=34;i++){const x=i*2000/34+rr(-15,15),u=(x/1000)%1,sl=Math.cos(Math.PI*u)*34;const dir=u<.5?0:180;l.push([p==0?pick(['willow','euc']):p==1?'euc':pick(['rosemary','euc','willow']),x,y(Math.max(0,Math.min(1999,x)))-14,(dir?180+sl:sl)+rr(-38,38),rr(130,215),p==0?-8:p*3])}cluster(c,l)}],
 'c-wreath':[1100,1100,c=>{seed=808;const l=[];for(let p=0;p<3;p++)for(let i=0;i<26;i++){const a=i/26*360+rr(-5,5),q=a*Math.PI/180;l.push([p==0?'willow':p==1?'euc':pick(['rosemary','euc','rosemary','willow']),550+Math.cos(q)*425,550+Math.sin(q)*425,a+90+rr(-26,30),rr(170,250),p==0?-8:p*3])}cluster(c,l)}],
 'c-corner':[800,800,c=>{seed=66;cluster(c,[['willow',820,820,-150,760,-6],['euc',800,840,-118,700,-3],['euc',830,780,-168,680,2],['willow',780,840,-100,600,2],['rosemary',830,830,-138,720,8],['euc',830,830,-140,520,6]])}]
};
