const ro=off('roaring',2600),two=off('two waves',4600),si=off('silence',7600);
s.reveal(pill('Engine noise',N,'left:110px;top:1262px;width:400px'),Math.min(ro,1800),{from:'up',distance:30});
s.reveal(pill('Flipped copy',A,'left:570px;top:1262px;width:400px'),two,{from:'up',distance:30});
s.every(t=>{const a=P(t,two-150,800),q=P(t,two+500,Math.max(700,si-two-300));draw(t,1,a*(1-.6*q),1-.6*q,q);});
