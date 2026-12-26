#!/usr/bin/env python3
"""Decode a local delivery, check the edit and optionally verify a preserved track."""
import argparse
import hashlib
import json
import math
import re
import subprocess as sp
from fractions import Fraction
from pathlib import Path

FF = ['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-v', 'error', '-xerror', '-n']
PROBE = ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe']


def local(p):
    if not p.is_file():
        raise ValueError(f'本地文件不存在 {p}')
    return str(p.resolve())


def run(cmd, stderr=False):
    done = sp.run(cmd, capture_output=True)
    if done.returncode:
        raise ValueError(done.stderr.decode(errors='replace')[-750:] or '解码失败')
    return (done.stderr if stderr else done.stdout).decode(errors='replace')


def media(p):
    return ['-protocol_whitelist', 'file,pipe', '-i', local(p)]


def track(p, typ):
    """Check encoded data AND timing. Container tags are deliberately ignored."""
    sel = typ + ':0'
    raw = run(FF + media(p) + ['-map', '0:'+sel, '-c', 'copy', '-f', 'streamhash', '-hash', 'sha256', '-'])
    stamps = run(PROBE + ['-select_streams', sel, '-show_entries',
                          'packet=pts_time,dts_time,duration_time,size', '-of', 'csv=p=0', local(p)])
    if not stamps.strip() or 'SHA256=' not in raw:
        raise ValueError(f'没有可比对的 {typ} 轨道')
    return dict(sha256=raw.strip().split('SHA256=')[-1].lower(),
                packet_timing_sha256=hashlib.sha256(stamps.encode()).hexdigest())


def sound(p):
    log = run(FF + ['-v', 'info'] + media(p) + ['-map', '0:a:0', '-af',
              'ebur128=peak=true:framelog=verbose', '-f', 'null', '-'], stderr=True)
    def measure(pattern):
        found = re.findall(pattern, log)
        if not found:
            return None
        return float(found[-1]) if found[-1] != '-inf' else '-inf'
    return dict(integrated_lufs=measure(r'\bI:\s+(-?[\d.]+|-inf)\s+LUFS'),
                true_peak_dbtp=measure(r'Peak:\s+(-?[\d.]+|-inf)\s+dBFS'))


def decode(p, fps):
    """Screen for unusually long identical thumbnails and dark frames for manual review."""
    cmd = FF + media(p) + ['-map', '0:v:0', '-vf', 'scale=96:54:flags=area,format=gray',
                          '-vsync', '0', '-f', 'rawvideo', '-']
    count, prev, still, dark, flags = 0, None, 0, None, []
    def record(key, start, end, seconds):
        if start is not None and end-start >= math.ceil(fps*seconds):
            flags.append(dict(review=key, frames=[start, end], seconds=[round(start/fps, 3), round(end/fps, 3)]))
    with sp.Popen(cmd, stdout=sp.PIPE) as proc:
        while True:
            buf = proc.stdout.read(96*54)
            if not buf:
                break
            if len(buf) != 96*54:
                raise ValueError('视频帧不完整')
            if buf != prev:
                record('identical_thumbnails', still, count, 1.0)
                still = count
            if max(buf) < 10:
                if dark is None:
                    dark = count
            elif dark is not None:
                record('dark', dark, count, 0.15)
                dark = None
            prev = buf
            count += 1
    if proc.returncode or not count:
        raise ValueError('视频解码失败或无画面')
    record('identical_thumbnails', still, count, 1.0)
    record('dark', dark, count, 0.15)
    return count, flags


def sheet(p, dest, count, width, height, candidates):
    positions = candidates or [int(count*(i+.5)/12) for i in range(12)]
    if len(positions) > 24:
        positions = [positions[round(i*(len(positions)-1)/23)] for i in range(24)]
    positions = sorted(set(max(0, min(x, count-1)) for x in positions))
    take = '+'.join('eq(n\\,'+str(x)+')' for x in positions)
    cols = min(len(positions), 4 if width >= height else 6)
    w = 360 if width >= height else 180
    vf = f'select={take},scale={w}:-2,tile={cols}x{math.ceil(len(positions)/cols)}:padding=3'
    run(FF + media(p) + ['-map', '0:v:0', '-vf', vf, '-frames:v', '1', '-q:v', '2', str(dest.resolve())])
    if not dest.is_file() or dest.stat().st_size == 0:
        raise ValueError('未生成抽帧图')
    return positions


def audit(a):
    streams = json.loads(run(PROBE + ['-show_streams', '-of', 'json', local(a.film)]))['streams']
    v = next((s for s in streams if s['codec_type']=='video'), None)
    au = next((s for s in streams if s['codec_type']=='audio'), None)
    if not v or v.get('disposition',{}).get('attached_pic'):
        raise ValueError('第一条画面轨不是可播放视频')
    width, height = v['width'], v['height']
    fps = float(Fraction(v['avg_frame_rate']))
    if fps <= 0:
        raise ValueError('帧率无效')
    n, flags = decode(a.film, fps)
    dur = float(v['duration']) if v.get('duration') not in (None,'N/A') else n / fps
    notes, errors, samples = [], [], []
    data = dict(file=a.film.name, video=dict(width=width, height=height, codec=v['codec_name'],
                fps=round(fps, 6), frames=n, duration=dur), audio=None,
                manual_review=flags, notes=notes, errors=errors)
    if v.get('nb_frames', 'N/A')!='N/A' and int(v['nb_frames'])!=n:
        errors.append('容器帧数与实际解码帧数不同')
    if v.get('avg_frame_rate')!=v.get('r_frame_rate'):
        notes.append('帧率不一致，抽帧时间为估算值，请核对时间戳')
    if au:
        info = data['audio'] = dict(codec=au['codec_name'], channels=au['channels'], sample_rate=au['sample_rate'])
        info.update(sound(a.film))
        if au.get('duration') not in (None,'N/A'):
            info['duration'] = float(au['duration'])
            if abs(info['duration']-dur)>max(0.08, 1/fps):
                errors.append('音画轨时长差超过容差')
        else:
            notes.append('音轨时长未取得')
        if abs(float(au.get('start_time',0))-float(v.get('start_time',0)))>max(0.08,1/fps):
            errors.append('音画轨起点差超过容差')
        if info['true_peak_dbtp'] in (None, '-inf'):
            notes.append('音轨未测得有效峰值，请确认是否有声')
        elif info['true_peak_dbtp'] >= 0:
            notes.append('真峰达到或超过 0 dBTP，复核混音')
    if (a.audio=='required' and not au) or (a.audio=='absent' and au):
        errors.append('音轨存在性与交付要求不符')
    if a.timing:
        t = json.loads(a.timing.read_text(encoding='utf-8'))
        if t['fps']<=0 or t['frames']<=0:
            raise ValueError('计划帧数或帧率无效')
        target_seconds = t['frames']/t['fps']
        if abs(n-target_seconds*fps)>.5001 or abs(dur-target_seconds)>.501/fps:
            errors.append('交付时长或帧数与计划不符')
        w, h = t['size']
        if abs(height-width*h/w)>1.01:
            errors.append('画面比例与计划不符')
        if a.match_master and (t['size']!=[width,height] or abs(t['fps']-fps)>0.0001 or t['frames']!=n):
            errors.append('母版尺寸、帧率或帧数与计划不符')
        pos = 0
        for s in t['shots']:
            if s['start']!=pos or s['end']<=pos:
                raise ValueError('镜头区间存在空缺、重叠或倒序')
            pos = s['end']
            samples.append(int((s['start']+s['end'])*0.5*fps/t['fps']))
        if pos!=t['frames']:
            raise ValueError('分镜结束帧不匹配')
        data['timeline'] = dict(shots=len(samples), cues=len(t.get('cues',[])), seconds=round(target_seconds,6))
    for key, typ, ref in [('audio','a',a.same_audio),('video','v',a.same_video)]:
        if ref:
            now, old = track(a.film,typ), track(ref,typ)
            data['same_'+key] = dict(reference=ref.name, match=now==old, current=now, previous=old)
            if now!=old:
                errors.append(key+' 轨的编码数据或时间戳发生变化')
    if a.sheet:
        data['sheet_frames'] = sheet(a.film,a.sheet,n,width,height,samples)
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('film',type=Path)
    for arg in ['timing','sheet','report','same-audio','same-video']:
        cli.add_argument('--'+arg, type=Path)
    cli.add_argument('--audio', choices=['auto','required','absent'], default='auto')
    cli.add_argument('--match-master', action='store_true', help='Also enforce exact size, frame rate and count.')
    a = cli.parse_args()
    try:
        if a.match_master and not a.timing:
            raise ValueError('--match-master 需配合 --timing')
        if a.sheet and a.sheet.suffix.lower() not in {'.jpg','.jpeg','.png'}:
            raise ValueError('抽帧图请使用 JPG 或 PNG')
        if a.report and a.report.suffix.lower()!='.json':
            raise ValueError('报告请使用 JSON')
        for out in (a.report,a.sheet):
            if out:
                if out.exists() or out.is_symlink():
                    raise ValueError(f'目标已存在 {out}')
                out.parent.mkdir(exist_ok=True,parents=True)
        result = audit(a)
        result['ok'] = not result['errors']
        msg = json.dumps(result, ensure_ascii=False, indent=2)
        if a.report:
            with a.report.open('x',encoding='utf-8') as f:
                f.write(msg+'\n')
        print(msg)
        if not result['ok']:
            raise SystemExit(1)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as e:
        cli.error(str(e))


if __name__=='__main__':
    main()
