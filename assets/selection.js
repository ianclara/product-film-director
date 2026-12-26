// Optional original study for example.json. No stock images, models or network requests.
// Geometry: a fluted dial with two beveled rims, projected from its local axial coordinates.
const blue='#343cfa', paper='#f3f3f0', ink='#101115', lime='#c6fc6c', pi=Math.PI;
const step=(u,a,b)=>Math.max(0,Math.min(1,(u-a)/(b-a)));
const ease=t=>1-(1-t)**4;
const between=(x,y,t)=>x+(y-x)*t;
function rect(g,x,y,w,h,r,c){
  g.fillStyle=c;g.beginPath();g.roundRect(x,y,w,h,r);g.fill();
}
function type(g,t,x,y,size,col,bold=650,align='left',tracking=-.05) {
  g.fillStyle=col;g.font=`${bold} ${size}px "Helvetica Neue",Arial,sans-serif`;
  g.textAlign=align;g.textBaseline='alphabetic';
  if('letterSpacing' in g)g.letterSpacing=(tracking*size)+'px';
  g.fillText(t,x,y);
}
function dial(g,x,y,r,tilt,roll,spin){
  g.save();g.translate(x,y);g.rotate(roll);g.scale(r,r);
  const h=Math.cos(tilt), z=Math.sin(tilt);
  // A point on the cylinder is (radius*cos(a),radius*sin(a),depth).
  const point=(a,rad,d)=>[Math.cos(a)*rad, h*Math.sin(a)*rad+z*d];
  function ring(d,rad,c,th=0){
    g.beginPath();g.ellipse(0,z*d,rad,rad*h,0,0,2*pi);
    if(th){g.lineWidth=th;g.strokeStyle=c;g.stroke();}
    else{g.fillStyle=c;g.fill();}
  }
  function grad(stops,from=[-1,-.5],to=[1,.5]){
    const paint=g.createLinearGradient(...from,...to);
    stops.forEach((color,i)=>paint.addColorStop(i/(stops.length-1),color));
    return paint;
  }
  function wall(top,bottom,rad,c){
    g.beginPath();g.ellipse(0,z*top,rad,rad*h,0,pi,0);
    g.ellipse(0,z*bottom,rad,rad*h,0,0,pi);g.closePath();g.fillStyle=c;g.fill();
  }
  const steel=grad(['#23262e','#d3d8e4','#fcfeff','#848591','#383941','#a4aab4','#f6f8ff','#757883','#2c303c'],[-1,0],[1,0]);
  wall(.22,.393,.943,'#111218');wall(.27,.306,.937,steel);
  wall(-.28,.243,.995,grad(['#0a0b28','#454fea','#8ea2ff','#3843fc','#2f2ad0','#171664','#121143','#29289c','#818dff','#11144b'],[-1,0],[1,0]));
  // Draw only the visible half of the grooves. Changing spin moves the ribs, not the key light.
  const pitch=2*pi/152;
  for(let i=0;i<77;i++){
    const a=i*pitch+(spin%pitch+pitch)%pitch;
    if(a>pi)continue;
    const p=point(a,.996,-.249),q=point(a,.996,.213),k=point(a+pitch*.23,.996,.213),j=point(a+pitch*.23,.996,-.249);
    g.beginPath();g.moveTo(...p);g.lineTo(...q);g.lineTo(...k);g.lineTo(...j);g.closePath();
    g.fillStyle='#030431a8';g.fill();
    g.lineWidth=.0045;g.strokeStyle='#d3dbff80';g.beginPath();g.moveTo(...p);g.lineTo(...q);g.stroke();
  }
  ring(-.271,.998,grad(['#e7f4ff','#647aff','#2424a1','#6e79ff','#e5eaff']));
  ring(-.284,.981,grad(['#7c94ff','#4858ff','#171bc7','#101272']));
  ring(-.283,.928,'#c6ccff99',.003);
  g.save();g.translate(0,-.284*z);g.scale(1,h);g.rotate(spin);
  g.lineCap='round';
  for(let i=0;i<43;i++){
    const a=.75*pi+1.5*pi*i/42;
    const len=i%7===0?.076:.032;
    g.strokeStyle=i%7===0?'#ffffff':'#dee6ff98';g.lineWidth=i%7===0?.012:.006;
    g.beginPath();g.moveTo(.858*Math.cos(a),.858*Math.sin(a));g.lineTo((.858-len)*Math.cos(a),(.858-len)*Math.sin(a));g.stroke();
  }
  g.restore();
  ring(-.29,.712,'#11115d');ring(-.295,.685,steel);
  ring(-.316,.665,grad(['#687bff','#343dff','#2427ce','#1b1c88']));
  for(let i=0;i<28;i++)ring(-.316,.25+i*.014,'#b1c4ff19',.0024);
  g.save();g.translate(0,-.32*z);g.scale(1,h);g.rotate(spin);
  rect(g,-.021,-.64,.042,.203,.02,'#e5ffb9');
  g.restore();g.restore();
}
function poster(g,k,x,y,w,h,angle,progress){
  g.save();g.translate(x,y);g.rotate(angle);g.scale(w/448,h/526);
  g.shadowColor='#00000038';g.shadowOffsetY=14;g.shadowBlur=35;
  const bg=[paper,blue,lime][k],fg=k===1?'white':ink;
  rect(g,-224,-263,448,526,24,bg);g.shadowColor='transparent';g.clip();
  if(k===0){
    dial(g,2,48,164,.68,-.35,progress*.28);
    type(g,'The dial.',-188,-155,72,fg);
  }else if(k===1){
    dial(g,69,112,304,1.09,.34,-.4+progress*.34);
    type(g,'In detail.',-188,-155,72,fg);
  }else {
    dial(g,-4,60,128,.04,0,-.7+progress*1.48);
    g.beginPath();g.arc(-4,60,155,-pi*.97,-pi*.15);
    g.strokeStyle=ink;g.lineWidth=4;g.stroke();
    g.beginPath();g.moveTo(122,-14);g.lineTo(135,-10);g.lineTo(137,-26);g.stroke();
    type(g,'Turn it.',-188,-155,72,fg);
  }
  g.restore();
}
function paintShot({ctx:g,W,H,shot:s,i,u}) {
  if(W/H!==16/9 || s.id!==['01','02','03','04'][i]) return false;
  g.scale(W/1920,H/1080);
  const t=ease(step(u,0,.6)), right=1805;
  g.fillStyle=i===2?ink:paper;g.fillRect(0,0,1920,1080);
  if(i<2){
    const b=i===1, pick=b?ease(step(u,.36,.59)):0, sweep=b?ease(step(u,0,.36)):0;
    if(b)rect(g,1920-1004*pick,0,1005,1080,0,'#dce1ff');
    const cx=1376+128*sweep,cy=543+95*sweep;
    g.save();g.translate(cx,cy+311);g.scale(1,.15);
    const shade=g.createRadialGradient(0,0,0,0,0,395);
    shade.addColorStop(0,'#1e205e40');shade.addColorStop(1,'#1e205e00');
    g.fillStyle=shade;g.fillRect(-400,-400,800,800);g.restore();
    const r=b?425+131*sweep-23*Math.sin(pi*pick):338+87*t;
    dial(g,cx,cy,r,b?.72+.27*sweep-.28*pick:1.06-.34*t,
      b?-.34+.70*sweep-.70*pick:-.61+.27*t,b?.12+.93*pick:-1.3+1.42*ease(u));
    const words=s.copy.split(' '),sz=b?166:221;
    type(g,b?words.slice(0,2).join(' '):words[0],115,(b?441:505)+80*(1-t),sz,ink);
    type(g,words[words.length-1],115,(b?598:705)+90*(1-ease(step(u,.04,.62))),sz,blue);
    if(b){
      const click=Math.sin(pi*step(u,.3,.45)),px=118,py=716;
      g.save();g.translate(px+195,py+50);g.scale(1-click*.07,1-click*.07);
      rect(g,-195,-50,390,100,52,pick?blue:ink);
      type(g,'Electric',-139,15,45,'#fff',550);
      g.beginPath();g.arc(136,0,24,0,2*pi);g.fillStyle=pick?lime:'#55565a';g.fill();
      if(pick){g.beginPath();g.moveTo(126,0);g.lineTo(134,8);g.lineTo(146,-8);g.strokeStyle=ink;g.lineWidth=4;g.stroke();}
      g.restore();
      const cursor=ease(step(u,0,.36));
      g.save();g.translate(461+219*(1-cursor)+200*pick,776+146*(1-cursor)+110*pick);
      g.globalAlpha=1-pick;g.rotate(-.33);
      g.beginPath();g.moveTo(0,0);g.lineTo(2,70);g.lineTo(18,57);g.lineTo(30,84);g.lineTo(47,77);g.lineTo(34,51);g.lineTo(58,51);
      g.closePath();g.fillStyle=ink;g.strokeStyle='white';g.lineWidth=6;g.stroke();g.fill();g.restore();
    }
  }else{
    const final=i===3,spread=final?1:ease(step(u,0,.55));
    const align=final?t:0;
    const y=between(625,614,align);
    type(g,s.copy,960,245+60*(1-t),122,final?ink:paper,650,'center');
    for(const k of [0,2,1]){
      const offset=k-1;
      poster(g,k,960+offset*(486+9*align)*spread,y+offset*offset*36*(1-align)+90*(1-spread),
        448,526,offset*.092*(1-align)*spread,final?1:u);
    }
  }
  const fg=i===2?paper:ink;
  for(let k=0;k<4;k++)rect(g,right-195+51*k,86,39,7,3,k===i?(i===2?lime:blue):i===2?'#505057':'#cfd0d3');
  type(g,'DESIGN STUDY',116,990,24,fg,600,'left',.13);
  type(g,'0'+(i+1)+'  /  04',right,990,23,fg,580,'right',.07);
  return true;
}
