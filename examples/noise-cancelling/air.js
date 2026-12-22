const k=2*Math.PI/450,w=2*Math.PI/3600,D=34;
const air=s.svgEl('g',{}),dots=[];
for(let r=0;r<8;r++)for(let c=0;c<46;c++){const x=70+c*21+s.rng.range(-6,6),y=530+r*36+s.rng.range(-8,8);
 dots.push({x,n:s.svgEl('circle',{cy:y.toFixed(1),r:7,fill:'var(--fr-ink)','fill-opacity':.75},air)});}
s.reveal(air,100,{from:'scale',scaleFrom:.96});
const lbl=s.add('div',{class:'fr-label',text:'Air',style:'position:absolute;left:80px;top:470px;font-size:30px'});s.reveal(lbl,200,{from:'left',distance:30});
const base=s.svgEl('line',{x1:60,x2:1020,y1:1040,y2:1040,stroke:'var(--fr-line)','stroke-width':3,'stroke-dasharray':'4 14'});s.draw(base,200);
const wv=line(N,12);s.reveal(wv.g,300,{from:'left',distance:60});
const cr=off('Crests',3000),tr=off('Troughs',5200);
const cg=s.svgEl('g',{}),tg=s.svgEl('g',{});
const marks=[];for(let i=0;i<4;i++){marks.push({i,off:Math.PI,c:s.svgEl('circle',{r:22,fill:R},cg),l:s.svgEl('line',{stroke:R,'stroke-width':4,'stroke-dasharray':'6 12'},cg),y:950});
 marks.push({i,off:0,c:s.svgEl('circle',{r:22,fill:A},tg),l:s.svgEl('line',{stroke:A,'stroke-width':4,'stroke-dasharray':'6 12'},tg),y:1130});}
s.reveal(cg,cr,{from:'up',distance:20});s.reveal(tg,tr,{from:'up',distance:20});
s.reveal(pill('Crest: squeezed',R,'left:90px;top:1262px;width:430px'),cr+150,{from:'up',distance:30});
s.reveal(pill('Trough: spread',A,'left:560px;top:1262px;width:430px'),tr+150,{from:'up',distance:30});
s.every(t=>{const ph=t*w;
 dots.forEach(d=>d.n.setAttribute('cx',(d.x+D*Math.sin(k*d.x-ph)).toFixed(1)));
 wv.set(curve(60,1020,x=>1040+90*Math.cos(k*x-ph)));
 marks.forEach(m=>{const span=1800;let x=((m.off+ph)/k+m.i*450)%span;const o=x>60&&x<1020?1:0;
  m.c.setAttribute('cx',x);m.c.setAttribute('cy',m.y);m.l.setAttribute('x1',x);m.l.setAttribute('x2',x);m.l.setAttribute('y1',820);m.l.setAttribute('y2',m.y-26);
  m.c.setAttribute('opacity',o);m.l.setAttribute('opacity',o*.8);});});
