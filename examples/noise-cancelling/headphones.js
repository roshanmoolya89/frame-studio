const cy=880;
const roar=(x,t)=>Math.sin(x/38-t/170)*.7+Math.sin(x/21-t/110)*.3;
const back=s.svgEl('g',{});
const outer=[-150,0,150].map(dy=>({dy,L:line(N,9,back),R:line(N,9,back)}));
const inner=line(N,9), flip=line(A,9), calm=line(R,11);
const hp=s.svgEl('g',{class:'gb'});
const ic=FR.icon(hp,'headphones',{x:540,y:cy,size:620,stroke:'var(--fr-ink)',width:1.25});
s.reveal(back,0,{from:'scale',scaleFrom:.96});
s.reveal(hp,150,{from:'scale',scaleFrom:.85});
const edge=x=>FR.clamp(x<540?(x+40)/140:(1120-x)/140,0,1);
const draw=(t,noise,anti,inAmp,calmO)=>{
 outer.forEach(o=>{const y=cy+110+o.dy,amp=o.dy?46:64;
  const n=x=>y+edge(x)*amp*noise*roar(x+o.dy,t);
  o.L.set(curve(-40,236,n));o.R.set(curve(844,1120,n));});
 const env=x=>Math.sin(Math.PI*(x-390)/300);
 inner.set(curve(390,690,x=>cy+110+env(x)*95*roar(x,t)),inAmp);
 flip.set(curve(390,690,x=>cy+110-env(x)*95*roar(x,t)),anti);
 calm.set(curve(390,690,x=>cy+110+env(x)*4*roar(x,t)),calmO);
};
