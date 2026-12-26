#!/usr/bin/env python3
"""Compile a product film plan into a frame-accurate cue sheet and local rehearsal."""
import argparse
import base64
import json
import math
from fractions import Fraction
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
KINDS = {'observed': '产品实测', 'provided': '提供素材', 'concept': '创意演绎', 'missing': '待核'}
MOVES = {'hold', 'push', 'pull', 'slide', 'flip', 'fan'}
TRACKS = {'vo', 'sfx', 'music'}
IMAGES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp'}
AUDIO = {'.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.aac': 'audio/aac', '.ogg': 'audio/ogg'}


def expect(ok, problem):
    if not ok:
        raise ValueError(problem)


def line(obj, key, where, required=True):
    value = obj.get(key, '')
    expect(isinstance(value, str) and (not required or value.strip()), f'{where}.{key} 需要文字')
    return value.strip()


def number(value, field, integer=False, allow_zero=False):
    valid = type(value) in ((int,) if integer else (float, int))
    if valid:
        valid = math.isfinite(value) and (value >= 0 if allow_zero else value > 0)
    expect(valid, f'{field} 需要{"非负" if allow_zero else "正"}{"整数" if integer else "数值"}')
    return Fraction(str(value))


def blob(root, name, allowed, embed):
    """Only files explicitly listed under the project folder can enter a preview."""
    expect(isinstance(name, str) and name.strip() and not Path(name).is_absolute(),
           '素材路径应相对分镜文件所在目录')
    p = (root / name).resolve()
    expect(root in p.parents and p.is_file(), f'文件不存在或不在项目内 {name}')
    mime = allowed.get(p.suffix.lower())
    expect(mime and p.stat().st_size > 0, f'不支持的格式或空文件 {name}')
    if embed:
        return f'data:{mime};base64,' + base64.b64encode(p.read_bytes()).decode('ascii')
    return ''


def compile_plan(raw, root, embed=False, require_sources=False):
    expect(isinstance(raw, dict), '计划顶层应是 JSON 对象')
    fps = int(number(raw.get('fps', 30), 'fps', True))
    size = raw.get('size', [1920, 1080])
    expect(type(size) is list and len(size) == 2 and
           all(type(v) is int and v > 0 and v % 2 == 0 for v in size), 'size 需要两个正偶数')
    bpm = number(raw['bpm'], 'bpm') if 'bpm' in raw else None
    plan = {'title': line(raw, 'title', 'plan'), 'fps': fps, 'size': size,
            'bpm': raw.get('bpm'), 'audience': line(raw, 'audience', 'plan', False),
            'goal': line(raw, 'goal', 'plan', False), 'sources': {}, 'shots': [], 'cues': []}
    assets, flags = {}, []
    for key in ('audience', 'goal'):
        if not plan[key]:
            flags.append('简报未填写 ' + key)
    sources = raw.get('sources', {})
    expect(isinstance(sources, dict), 'sources 需要用素材 ID 索引')
    for key, src in sources.items():
        expect(isinstance(key, str) and key.strip() and isinstance(src, dict), '素材缺少 ID 或属性')
        kind = line(src, 'kind', key)
        expect(kind in KINDS, f'{key} 需要选择材料类型 {sorted(KINDS)}')
        info = {'kind': kind, 'label': KINDS[kind], 'note': line(src, 'note', key)}
        if 'image' in src:
            info['image'] = line(src, 'image', key)
            expect(kind != 'missing', f'{key} 为待核，示意图片请单列为 concept')
        plan['sources'][key] = info
    shots = raw.get('shots')
    expect(isinstance(shots, list) and shots, '至少写一个镜头')
    pos, by_id, pending = Fraction(0), {}, []
    for i, s in enumerate(shots):
        where = f'shots[{i}]'
        expect(isinstance(s, dict), f'{where} 需要一个对象')
        sid = line(s, 'id', where)
        expect(sid not in by_id, f'重复镜头 ID {sid}')
        units = [u for u in ('frames', 'seconds', 'beats') if u in s]
        expect(len(units) == 1, f'{sid} 时长在 frames / seconds / beats 中选一项')
        unit = units[0]
        span = number(s[unit], f'{sid}.{unit}', unit == 'frames')
        if unit == 'seconds':
            span *= fps
        if unit == 'beats':
            expect(bpm is not None, f'{sid} 按拍计算需提供 bpm')
            span *= fps * 60 / bpm
        start = round(pos)
        pos += span
        end = round(pos)
        expect(end > start, f'{sid} 不足一帧')
        refs = s.get('sources', [])
        expect(type(refs) is list and all(isinstance(x, str) and x in sources for x in refs),
               f'{sid} 引用的素材不存在，请先在 sources 中登记')
        expect(len(refs) == len(set(refs)), f'{sid} 重复引用同一素材')
        for key in refs:
            src = plan['sources'][key]
            if 'image' in src and key not in assets:
                assets[key] = blob(root, src['image'], IMAGES, embed)
        needs = [key for key in refs if plan['sources'][key]['kind'] == 'missing']
        if not refs or needs:
            pending.append(sid)
            flags.append(f'{sid} 待核素材 ' + (', '.join(needs) if needs else '未登记'))
        elif all(plan['sources'][k]['kind'] == 'concept' for k in refs):
            flags.append(f'{sid} 纯演绎，不能据此认定产品能力')
        move, tone = s.get('move', 'hold'), s.get('tone', 'light')
        expect(isinstance(move, str) and move in MOVES, f'{sid} 未知预演动作 {move}')
        expect(move!='flip' or len(refs)<=2, f'{sid} 翻面最多显示正反两张，请用 fan 展开多张')
        expect(tone in ('light', 'ink', 'brand'), f'{sid} 未知色调 {tone}')
        rec = dict(id=sid, start=start, end=end, sources=refs, move=move, tone=tone)
        for field in ('intent', 'action', 'copy', 'camera', 'exit'):
            rec[field] = line(s, field, sid, field in ('intent', 'action'))
        rec['pending'] = sid in pending
        plan['shots'].append(rec)
        by_id[sid] = rec
    plan['frames'] = round(pos)
    if require_sources and pending:
        raise ValueError('以下镜头仍有待核或未登记素材 ' + ', '.join(pending))
    cues = raw.get('cues', [])
    expect(isinstance(cues, list), 'cues 需要数组')
    for n, c in enumerate(cues):
        name = f'cues[{n}]'
        expect(isinstance(c, dict), f'{name} 需要一个对象')
        track = line(c, 'track', name)
        expect(track in TRACKS, f'{name} 轨道需为 vo、sfx 或 music')
        expect(('frame' in c) != ('shot' in c), f'{name} 选用 frame 或 shot 加 offset 定位')
        if 'shot' in c:
            sid = line(c, 'shot', name)
            expect(sid in by_id, f'{name} 未找到镜头 {sid}')
            shot = by_id[sid]
            at = shot['start'] + int(number(c.get('offset', 0), name+'.offset', True, True))
            expect(at < shot['end'], f'{name} 偏移超过 {sid}，跨镜提前声可用绝对 frame 定位')
        else:
            expect('offset' not in c, f'{name} 绝对 frame 无需 offset')
            at = int(number(c['frame'], name+'.frame', True, True))
        length = int(number(c.get('frames', 1), name+'.frames', True))
        expect(at+length <= plan['frames'], f'{name} 起止点超出全片长度')
        plan['cues'].append(dict(frame=at, end=at+length, track=track, label=line(c, 'label', name)))
    plan['cues'].sort(key=lambda v: v['frame'])
    plan['pending'] = pending
    plan['notes'] = flags
    return plan, assets


def board(p):
    fps = p['fps']

    def esc(s):
        return str(s).replace('\\', '\\\\').replace('|', '\\|').replace('\n', ' ')

    def row(*items):
        return '| ' + ' | '.join(esc(i) for i in items) + ' |'

    out = [f"# {p['title']} · 分镜与声音", '',
           f"{p['frames']/fps:.3f} 秒 · {fps} fps · {p['frames']} 帧 · {p['size'][0]} × {p['size'][1]}",
           '', '观众　' + (p['audience'] or '未填写'), '', '目标　' + (p['goal'] or '未填写'), '',
           '## 镜头表', '', '以下为左闭右开的帧区间。', '',
           row('镜号', '帧', '秒', '新信息', '屏显', '动作', '摄影机', '接下一镜', '依据'),
           '|---|---|---|---|---|---|---|---|---|']
    for s in p['shots']:
        out.append(row(s['id'], f"{s['start']}–{s['end']}",
                       f"{s['start']/fps:.3f}–{s['end']/fps:.3f}", s['intent'], s['copy'],
                       s['action'], s['camera'], s['exit'], ' · '.join(s['sources']) or '待核'))
    dialogue = [c['label'] for c in p['cues'] if c['track']=='vo']
    if dialogue:
        out.extend(['', '## 完整旁白稿', '', '\n\n'.join(dialogue)])
    out.extend(['', '## 声音时间点', ''])
    if p['cues']:
        out.extend([row('开始帧', '结束帧', '起始秒', '轨道', '台词或声音'), '|---|---|---|---|---|'])
    else:
        out.append('已载入混音，未单列声音节点。' if p.get('has_mix') else '本次预演为静音，未安排声音节点。')
    for c in p['cues']:
        out.append(row(c['frame'], c['end'], f"{c['frame']/fps:.3f}", c['track'], c['label']))
    out.extend(['', '## 素材索引', ''])
    for key, src in p['sources'].items():
        out.append(f"- {key} · {src['label']} · {src['note']}")
    if p['notes']:
        out.extend(['', '## 复核提示', ''] + ['- ' + n for n in p['notes']])
    return '\n'.join(out) + '\n'


def emit(plan, assets, audio, dest, paint='null'):
    names = ['timing.json', 'storyboard.md', 'animatic.html']
    expect(not any((dest / name).exists() or (dest / name).is_symlink() for name in names),
           '目标已有同名文件，请换用新版本输出目录')
    data = json.dumps(dict(plan=plan, images=assets, audio=audio), ensure_ascii=False)
    text = (ASSETS/'animatic.html').read_text(encoding='utf-8')
    expect(text.count('/*PLAN_DATA*/') == text.count('/*SHOT_PAINTER*/') == 1, '预演模板标识异常')
    html = text.replace('/*SHOT_PAINTER*/', paint).replace('/*PLAN_DATA*/', data.replace('<', '\\u003c'), 1)
    dest.mkdir(parents=True, exist_ok=True)
    for name, value in zip(names, [json.dumps(plan, ensure_ascii=False, indent=2)+'\n', board(plan), html]):
        with (dest/name).open('x', encoding='utf-8') as f:
            f.write(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', type=Path)
    parser.add_argument('--out', type=Path, help='Omit to check the plan without creating files.')
    parser.add_argument('--require-sources', action='store_true', help='Fail on missing or unspecified evidence.')
    parser.add_argument('--paint',type=Path,help='Optionally embed a trusted, reviewed local JS drawing function.')
    args = parser.parse_args()
    try:
        raw = json.loads(args.plan.read_text(encoding='utf-8'))
        root = args.plan.resolve().parent
        p, assets = compile_plan(raw, root, bool(args.out), args.require_sources)
        audio = blob(root, raw['mix'], AUDIO, bool(args.out)) if 'mix' in raw else ''
        p['has_mix'] = 'mix' in raw
        paint = 'null'
        if args.paint:
            expect(args.paint.is_file() and args.paint.suffix.lower()=='.js', '请指定本地 .js 画面函数')
            body = args.paint.read_text(encoding='utf-8').strip()
            expect(body and '</script' not in body.lower(), '画面函数不能为空或含 HTML 结束标签')
            paint = '(function(){\n'+body+'\nreturn paintShot;\n})()'
        if args.out:
            emit(p, assets, audio, args.out, paint)
        print(json.dumps(dict(frames=p['frames'], seconds=round(p['frames']/p['fps'], 5),
                              shots=len(p['shots']), cues=len(p['cues']), notes=p['notes'],
                              mix='provided' if 'mix' in raw else 'silent'), ensure_ascii=False))
    except (ValueError, OSError, OverflowError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
