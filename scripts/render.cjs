#!/usr/bin/env node
'use strict';
// Render frame-addressable local HTML. No web server and no image sequence on disk.
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {spawn} = require('node:child_process');
const usage = 'node render.cjs input.html new.mp4 [--width 768] [--fps 15] [--audio mix.wav | --silent] [--picture]';
function assert(condition, msg) { if (!condition) throw new Error(msg); }
function browserConfig() {
  const modules = [process.env.PLAYWRIGHT_PATH, 'playwright', 'playwright-core'].filter(Boolean);
  let chromium;
  for (const name of modules) {
    let location;
    try { location = require.resolve(name,{paths:[process.cwd(),__dirname]}); } catch { continue; }
    chromium = require(location).chromium;
    if (chromium) break;
  }
  assert(chromium, '未找到 Playwright。可用 PLAYWRIGHT_PATH 指定本地模块目录。');
  const executablePath = process.env.CHROME_BIN || chromium.executablePath();
  assert(executablePath && fs.existsSync(executablePath), '用 CHROME_BIN 指向已安装的 Chromium 或 Chrome。');
  return {chromium,executablePath};
}
function parse(argv) {
  if (argv.includes('--help')) { console.log(usage); return; }
  const [html, out, ...args] = argv;
  assert(html && out && /\.mp4$/i.test(out), usage);
  const opt = {html:path.resolve(html),out:path.resolve(out)};
  for (let i=0;i<args.length;i++) {
    const key = args[i];
    if (key === '--silent') { opt.silent = true; continue; }
    if (key === '--picture') { opt.picture = true; continue; }
    assert(['--audio','--width','--fps'].includes(key) && args[i+1],usage);
    const value = args[++i];
    if(key==='--audio') opt.audio = path.resolve(value);
    else {
      assert(Number.isSafeInteger(+value) && +value>0 && (key!=='--width' || +value%2===0),usage);
      opt[key.slice(2)] = +value;
    }
  }
  assert(!opt.audio || !opt.silent, usage);
  for (const p of [opt.html,opt.audio].filter(Boolean)) assert(fs.statSync(p).isFile(),`未找到 ${p}`);
  assert(!fs.lstatSync(opt.out,{throwIfNoEntry:false}),'目标已存在，请换用新文件名');
  return opt;
}
async function run(opt) {
  if(!opt) return;
  const {chromium,executablePath}=browserConfig();
  const browser = await chromium.launch({headless:true,executablePath});
  let pipe, done, problem;
  try {
    const page=await browser.newPage({deviceScaleFactor:1,serviceWorkers:'block',offline:true});
    const fail = err=>{problem ||= err instanceof Error ? err : new Error(String(err));};
    page.on('pageerror', fail);
    await page.route('**/*',route=>{
      const url=route.request().url();
      if (/^(file|data|blob):/.test(url)) return route.continue();
      fail('画面引用外部请求，请改用本地素材');
      return route.abort();
    });
    const url=pathToFileURL(opt.html);
    url.searchParams.set('render','1');
    if (opt.picture) url.searchParams.set('picture','1');
    await page.goto(url.href,{waitUntil:'load',timeout:30000});
    const src=await page.evaluate(async()=>{
      const film=window.film;
      if(!film || typeof film.render!=='function') throw Error('页面需提供 window.film.render(frame)');
      let timer;
      try {
        await Promise.race([Promise.all([film.ready,document.fonts.ready]),
          new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('等待画面素材就绪超时')),30000);})]);
      } finally {clearTimeout(timer);}
      return {size:film.size,frames:film.frames,fps:film.fps,hasAudio:!!film.hasAudio,picture:!!film.picture};
    });
    if(problem) throw problem;
    assert(!opt.picture || src.picture, '页面没有净画面绘制接口');
    assert(!src.hasAudio || opt.audio || opt.silent, '预演已带声音。请用 --audio 指定对应混音，或明确加 --silent 导出无声版。');
    assert(Array.isArray(src.size) && src.size.length===2 && src.size.every(x=>Number.isSafeInteger(x)&&x>0&&x%2===0)
      && [src.fps,src.frames].every(x=>Number.isSafeInteger(x)&&x>0),'页面的 size、fps 或 frames 无效');
    const width=opt.width || src.size[0], height=Math.max(2,Math.round(width*src.size[1]/src.size[0]/2)*2);
    const fps=opt.fps||src.fps, frames=Math.round(src.frames*fps/src.fps);
    assert(frames>0 && fps<=src.fps,'导出帧率应不高于源帧率，时长至少一帧');
    // Design coordinates stay fixed. Only the encoded picture is scaled.
    await page.setViewportSize({width:src.size[0],height:src.size[1]});
    const session=await page.context().newCDPSession(page);
    const ff=['-nostdin','-n','-v','error','-xerror','-f','image2pipe','-framerate',String(fps),'-c:v','mjpeg','-i','pipe:0'];
    if(opt.audio) ff.push('-i',opt.audio,'-map','0:v:0','-map','1:a:0','-af',`apad,atrim=end=${frames/fps}`,'-c:a','aac','-ar','48000','-b:a','192k');
    else ff.push('-map','0:v:0','-an');
    ff.push('-vf',`scale=${width}:${height}:out_color_matrix=bt709:out_range=tv,format=yuv420p`,
      '-c:v','libx264','-preset','veryfast','-crf','17','-colorspace','bt709','-movflags','+faststart',opt.out);
    fs.mkdirSync(path.dirname(opt.out),{recursive:true});
    pipe=spawn('ffmpeg',ff,{stdio:['pipe','ignore','inherit']});
    done=new Promise(resolve=>{
      pipe.once('error',err=>{fail(err);resolve(-1);});
      pipe.once('close',code=>{if(code!==0)fail(`ffmpeg 退出码 ${code}`); resolve(code);});
    });
    pipe.stdin.on('error',fail);
    for(let i=0;i<frames;i++) {
      if(problem)throw problem;
      // Capture the actual drawing buffer. A physical browser window can be
      // smaller than the requested viewport, especially on portrait projects.
      let data=await page.evaluate(async n=>{
        const film=window.film;
        await film.render(n);
        const canvas=film.sourceCanvas;
        if(!canvas)return null;
        if(canvas.width!==film.size[0] || canvas.height!==film.size[1])
          throw Error('画布像素尺寸与分镜计划不一致');
        return canvas.toDataURL('image/jpeg',.96).split(',')[1];
      },Math.floor(i*src.fps/fps));
      // Multi-layer HTML scenes can leave sourceCanvas unset.
      if(!data)({data}=await session.send('Page.captureScreenshot',{
        format:'jpeg', quality:96, fromSurface:true, captureBeyondViewport:true,
        clip:{x:0, y:0, width:src.size[0], height:src.size[1], scale:1}
      }));
      if(problem)throw problem;
      await new Promise((resolve,reject)=>pipe.stdin.write(Buffer.from(data,'base64'),err=>err?reject(err):resolve()));
    }
    pipe.stdin.end();
    await done;
    if(problem)throw problem;
    console.log(JSON.stringify({file:path.basename(opt.out),frames,fps,width,height,seconds:frames/fps,audio:!!opt.audio}));
  } finally {
    if(pipe && pipe.exitCode===null && pipe.pid){pipe.kill('SIGTERM');await done;}
    await browser.close();
  }
}
(async()=>run(parse(process.argv.slice(2))))().catch(e=>{console.error(e.message); process.exitCode=1;});
