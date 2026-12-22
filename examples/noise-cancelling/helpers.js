const N='var(--fr-accent-3)',A='var(--fr-accent-2)',R='var(--fr-accent)';
const off=(w,f)=>s.word(w,f)-s.start;
const P=(t,a,d)=>FR.progress(t-s.start,a,a+d,'inOutCubic');
const line=(c,w,parent)=>{const g=s.svgEl('g',{},parent||s.svg);
 const mk=(sw,o)=>s.svgEl('path',{fill:'none',stroke:c,'stroke-width':sw,'stroke-opacity':o,'stroke-linecap':'round','stroke-linejoin':'round'},g);
 const p=[mk(w*3.2,.16),mk(w,1)];return {g,set:(d,o)=>p.forEach((n,i)=>{n.setAttribute('d',d);if(o!==undefined)n.setAttribute('stroke-opacity',(i?1:.16)*o);})};};
const curve=(x0,x1,f)=>{let d='';for(let x=x0;x<=x1;x+=6)d+=(d?'L':'M')+x+' '+f(x).toFixed(1);return d;};
const pill=(txt,c,css)=>{const p=s.add('div',{class:'fr-pill',style:'position:absolute;font-size:32px;gap:16px;justify-content:center;'+css});
 s.add('span',{style:'flex:none;width:20px;height:20px;border-radius:50%;background:'+c},p);p.appendChild(document.createTextNode(txt));return p;};
