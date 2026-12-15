// Explainer diagrams D1-D9 and chapter cards (docs/videos/explainer_script.md section 5). 1920x1080.
// Every number comes from FACTS, which mirrors the script's "Facts used" table.
import React from 'react';
import {AbsoluteFill, Easing, interpolate, Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import {c, fonts} from './theme';
import {Background, Counter, Mono, Tag, Words} from './ui';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ease = Easing.out(Easing.cubic);

export const FACTS = {
  detector: [
    {name: 'YOLO26n', map: 0.982, ms: 4.1, params: '2.5 M', win: true},
    {name: 'RT-DETR-L', map: 0.974, ms: 44.2, params: '32.8 M', win: false},
  ],
  classifier: [
    {name: 'DINOv3 + linear probe', acc: 83.3, wrong: 0.6, win: true},
    {name: 'DINOv3 + k-NN', acc: 80, wrong: 1.9, win: false},
    {name: 'fine-tuned ViT-B', acc: 71, wrong: 11.3, win: false},
    {name: 'YOLO26n-cls', acc: 62, wrong: 17.3, win: false},
  ],
  funnel: [
    {label: 'grasp cycles', n: 64},
    {label: 'right material', n: 62},
    {label: 'item grasped', n: 27},
    {label: 'right bin', n: 26},
  ],
  scenes: [
    {label: 'one bottle / can / jug', ok: 18, of: 19},
    {label: 'two items apart', ok: 6, of: 9},
    {label: 'pile / item on item', ok: 3, of: 14},
    {label: 'bottle caps', ok: 0, of: 16},
  ],
  timeline: [
    {date: 'SEP 18', label: 'proposal'},
    {date: 'OCT 20', label: 'open table · whole-task ACT'},
    {date: 'NOV 3', label: 'box · trap doors'},
    {date: 'NOV 30', label: 'dataset v1 · 83 demos'},
    {date: 'DEC 2–15', label: 'dataset v2 · 376 demos'},
    {date: 'DEC 13', label: 'Diffusion vs ACT'},
    {date: 'DEC 15', label: 'live runs'},
  ],
};

const Title: React.FC<{kicker: string; title: string}> = ({kicker, title}) => (
  <div style={{position: 'absolute', left: 120, top: 90}}>
    <Mono size={26} color={c.cyan}>{kicker}</Mono>
    <Words text={title} size={64} every={3} style={{marginTop: 10}} />
  </div>
);

/** Thin chapter bar at the top: 10 ticks, the current one filled. */
export const ChapterBar: React.FC<{index: number; name: string}> = ({index, name}) => (
  <div style={{position: 'absolute', left: 120, right: 120, top: 38, display: 'flex', alignItems: 'center', gap: 10}}>
    <Mono size={20} color={c.text} style={{width: 330}}>
      {String(index).padStart(2, '0')} · {name.toUpperCase()}
    </Mono>
    {Array.from({length: 10}).map((_, i) => (
      <div key={i} style={{flex: 1, height: 3, background: i < index ? c.cyan : i === index ? `${c.cyan}AA` : '#FFFFFF18'}} />
    ))}
  </div>
);

/** D1: project timeline; `upTo` = how many milestones are lit. */
export const Timeline: React.FC<{upTo: number; compact?: boolean}> = ({upTo, compact = false}) => {
  const f = useCurrentFrame();
  const items = FACTS.timeline;
  const y = compact ? 860 : 560;
  const prog = interpolate(f, [0, 25], [0, 1], {...clamp, easing: ease});
  return (
    <div style={{position: 'absolute', left: 160, right: 160, top: y}}>
      <div style={{position: 'absolute', left: 0, right: 0, top: 9, height: 2, background: '#FFFFFF22'}} />
      <div style={{position: 'absolute', left: 0, width: `${(prog * Math.max(0, upTo - 1)) / (items.length - 1) * 100}%`, top: 9, height: 2, background: c.cyan, boxShadow: `0 0 10px ${c.cyan}`}} />
      {items.map((it, i) => {
        const x = (i / (items.length - 1)) * 100;
        const lit = i < upTo;
        const cur = i === upTo - 1;
        return (
          <div key={i} style={{position: 'absolute', left: `${x}%`, transform: 'translateX(-50%)', textAlign: 'center', width: 220}}>
            <div style={{width: cur ? 20 : 14, height: cur ? 20 : 14, margin: '0 auto', marginTop: cur ? -1 : 2, borderRadius: 10, background: lit ? c.cyan : c.bg1, border: `2px solid ${lit ? c.cyan : '#FFFFFF33'}`, boxShadow: cur ? `0 0 16px ${c.cyan}` : 'none'}} />
            {!compact || cur ? (
              <>
                <Mono size={compact ? 20 : 22} color={lit ? c.text : c.steel} style={{marginTop: 14}}>{it.date}</Mono>
                <div style={{fontFamily: fonts.body, fontSize: compact ? 18 : 22, color: lit ? c.steel : '#FFFFFF44', marginTop: 6}}>{it.label}</div>
              </>
            ) : null}
          </div>
        );
      })}
    </div>
  );
};

/** Chapter card: number, title, the timeline lit up to this chapter's milestone. */
export const ChapterCard: React.FC<{index: number; title: string; upTo: number}> = ({index, title, upTo}) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Background />
      <div style={{position: 'absolute', left: 160, top: 330}}>
        <div style={{fontFamily: fonts.mono, fontSize: 30, color: c.cyan, opacity: interpolate(f, [0, 8], [0, 1], clamp)}}>{String(index).padStart(2, '0')}</div>
        <Words text={title} size={110} every={4} style={{marginTop: 8}} />
      </div>
      <Timeline upTo={upTo} compact />
    </AbsoluteFill>
  );
};

/** Box with a label used in flow diagrams. */
const Node: React.FC<{x: number; y: number; w?: number; label: string; sub?: string; color?: string; start: number; kind?: 'model' | 'math'}> = ({x, y, w = 250, label, sub, color = c.cyan, start, kind = 'math'}) => {
  const f = useCurrentFrame();
  const t = f - start;
  if (t < 0) return null;
  const o = interpolate(t, [0, 6], [0, 1], clamp);
  const s = interpolate(t, [0, 8], [0.9, 1], {...clamp, easing: Easing.out(Easing.back(2))});
  return (
    <div style={{position: 'absolute', left: x, top: y, width: w, transform: `scale(${s})`, opacity: o, padding: '16px 18px', background: kind === 'model' ? `${color}1A` : 'rgba(13,19,27,0.9)', border: `1.5px ${kind === 'model' ? 'solid' : 'dashed'} ${color}`, borderRadius: 10, boxShadow: kind === 'model' ? `0 0 22px ${color}44` : 'none'}}>
      <div style={{fontFamily: fonts.head, fontSize: 28, fontWeight: 600, color: c.text}}>{label}</div>
      {sub && <div style={{fontFamily: fonts.mono, fontSize: 18, color: c.steel, marginTop: 6}}>{sub}</div>}
    </div>
  );
};

const Arrow: React.FC<{x1: number; y1: number; x2: number; y2: number; start: number; color?: string}> = ({x1, y1, x2, y2, start, color = '#FFFFFF66'}) => {
  const f = useCurrentFrame();
  const k = interpolate(f - start, [0, 8], [0, 1], {...clamp, easing: ease});
  if (k <= 0) return null;
  const xe = x1 + (x2 - x1) * k;
  const ye = y1 + (y2 - y1) * k;
  const ang = Math.atan2(y2 - y1, x2 - x1);
  return (
    <svg style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}} width={1} height={1}>
      <line x1={x1} y1={y1} x2={xe} y2={ye} stroke={color} strokeWidth={2} />
      {k > 0.95 && <polygon points={`${x2},${y2} ${x2 - 12 * Math.cos(ang - 0.4)},${y2 - 12 * Math.sin(ang - 0.4)} ${x2 - 12 * Math.cos(ang + 0.4)},${y2 - 12 * Math.sin(ang + 0.4)}`} fill={color} />}
    </svg>
  );
};

/** D2: one end-to-end policy (left) vs the split (right). `half` = 'left' | 'both'. */
export const OneVsSplit: React.FC<{half: 'left' | 'both'}> = ({half}) => (
  <AbsoluteFill>
    <Background />
    <Title kicker="D2 · TWO WAYS TO BUILD IT" title={half === 'left' ? 'Attempt 1: one model does everything' : 'Pivot: models only where needed'} />
    <Node x={120} y={420} w={220} label="Cameras" start={6} />
    <Arrow x1={345} y1={470} x2={425} y2={470} start={12} />
    <Node x={430} y={390} w={300} label="ACT policy" sub="whole task, ~18 h training" color={c.fail} start={14} kind="model" />
    <Arrow x1={735} y1={470} x2={815} y2={470} start={20} />
    <Node x={820} y={420} w={160} label="Arm" start={22} />
    <Mono size={22} style={{position: 'absolute', left: 120, top: 600, width: 860}} color={c.steel}>
      when it fails: was it seeing, grasping or carrying?
    </Mono>
    {half === 'both' && (
      <>
        <div style={{position: 'absolute', left: 1040, top: 300, bottom: 160, width: 1, background: '#FFFFFF22'}} />
        <Node x={1100} y={330} w={330} label="What is it?" sub="YOLO26n + DINOv3 probe" color={c.plastic} start={10} kind="model" />
        <Node x={1100} y={480} w={330} label="How to grab it?" sub="ACT, only the ~3 s grasp" color={c.plastic} start={20} kind="model" />
        <Node x={1480} y={330} w={330} label="Everything else" sub="state machine + scripted moves" start={30} />
        <Node x={1480} y={480} w={330} label="Not sure?" sub="ESP32 trap doors" color={c.other} start={40} />
        <div style={{position: 'absolute', left: 1100, top: 660, display: 'flex', gap: 30}}>
          <Tag text="MODEL" color={c.plastic} start={50} size={22} />
          <Tag text="MATH" color={c.steel} start={54} size={22} />
        </div>
      </>
    )}
  </AbsoluteFill>
);

/** D3: one demonstration as a bar; the grasp (17 %, 3.1 s) lights up. */
export const DemoBar: React.FC = () => {
  const f = useCurrentFrame();
  const segs = [
    {label: 'hover', w: 22, model: false},
    {label: 'GRASP · 3.1 s', w: 17, model: true},
    {label: 'carry', w: 31, model: false},
    {label: 'release', w: 10, model: false},
    {label: 'home', w: 20, model: false},
  ];
  const lit = interpolate(f, [30, 45], [0, 1], clamp);
  let acc = 0;
  return (
    <AbsoluteFill>
      <Background />
      <Title kicker="D3 · ONE DEMONSTRATION" title="The hard part is 17 % of the time" />
      <div style={{position: 'absolute', left: 160, right: 160, top: 470, height: 110}}>
        {segs.map((s, i) => {
          const left = acc;
          acc += s.w;
          const o = interpolate(f, [i * 4, i * 4 + 8], [0, 1], clamp);
          const col = s.model ? `rgba(61,245,176,${0.2 + 0.6 * lit})` : `rgba(138,155,176,${0.22 - 0.1 * lit})`;
          return (
            <div key={i} style={{position: 'absolute', left: `${left}%`, width: `${s.w}%`, top: 0, bottom: 0, background: col, borderRight: `2px solid ${c.bg0}`, opacity: o, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: s.model ? `0 0 ${30 * lit}px ${c.plastic}66` : 'none'}}>
              <Mono size={22} color={s.model ? c.text : c.steel}>{s.label}</Mono>
            </div>
          );
        })}
      </div>
      <div style={{position: 'absolute', left: 160, top: 620, opacity: lit}}>
        <Mono size={26} color={c.plastic}>MODEL: the grasp</Mono>
        <Mono size={26} color={c.steel} style={{marginTop: 10}}>SCRIPTED: smooth minimum-jerk moves between captured poses</Mono>
      </div>
    </AbsoluteFill>
  );
};

/** D4: the whole loop, built node by node. */
export const Pipeline: React.FC = () => {
  const s = 12; // frames between nodes
  const row1 = 260;
  const row2 = 560;
  return (
    <AbsoluteFill>
      <Background />
      <Title kicker="D4 · THE LOOP" title="" />
      <Node x={100} y={row1} w={250} label="Tray changed" sub="background diff" start={0} />
      <Arrow x1={355} y1={row1 + 45} x2={395} y2={row1 + 45} start={s * 1 - 4} />
      <Node x={400} y={row1} w={230} label="Item still" sub="0.5 s" start={s * 1} />
      <Arrow x1={635} y1={row1 + 45} x2={675} y2={row1 + 45} start={s * 2 - 4} />
      <Node x={680} y={row1} w={250} label="YOLO26n" sub="finds the item" start={s * 2} kind="model" color={c.plastic} />
      <Arrow x1={935} y1={row1 + 45} x2={975} y2={row1 + 45} start={s * 3 - 4} />
      <Node x={980} y={row1} w={300} label="DINOv3 probe" sub="what material?" start={s * 3} kind="model" color={c.plastic} />
      <Arrow x1={1285} y1={row1 + 45} x2={1335} y2={row1 + 45} start={s * 4 - 4} />
      <Node x={1340} y={row1 - 70} w={240} label="metal" color={c.metal} start={s * 4} />
      <Node x={1340} y={row1 + 50} w={240} label="plastic" color={c.plastic} start={s * 4} />
      <Arrow x1={1460} y1={row1 + 150} x2={1460} y2={row2 - 10} start={s * 5} />
      <Node x={1340} y={row2} w={240} label="Hover" sub="scripted" start={s * 5 + 6} />
      <Arrow x1={1335} y1={row2 + 45} x2={1185} y2={row2 + 45} start={s * 6} />
      <Node x={930} y={row2} w={250} label="ACT grasp" sub="pick model" start={s * 6 + 4} kind="model" color={c.plastic} />
      <Arrow x1={925} y1={row2 + 45} x2={795} y2={row2 + 45} start={s * 7} />
      <Node x={540} y={row2} w={250} label="Grasp check" sub="gripper servo load" start={s * 7 + 4} />
      <Arrow x1={535} y1={row2 + 45} x2={395} y2={row2 + 45} start={s * 8} />
      <Node x={100} y={row2} w={290} label="Carry → bin" sub="scripted" start={s * 8 + 4} />
      {/* doubt branch */}
      <Arrow x1={1255} y1={row1 + 100} x2={1255} y2={820} start={s * 9} color={c.other} />
      <Arrow x1={665} y1={row2 + 100} x2={665} y2={820} start={s * 9 + 4} color={c.other} />
      <Node x={600} y={830} w={720} label="Trap doors → mixed bin" sub="other · confidence < 0.60 · 3 failed grasps" color={c.other} start={s * 9 + 8} />
    </AbsoluteFill>
  );
};

/** D5: dataset counters. */
export const DataCounters: React.FC = () => (
  <AbsoluteFill>
    <Background />
    <Title kicker="D5 · DATA" title="Everything recorded by us, in the box" />
    {[
      {n: 376, label: 'pick demos (Dec)', col: c.text, at: 0},
      {n: 64650, label: 'frames', col: c.text, at: 10},
      {n: 68, label: 'start positions', col: c.cyan, at: 20},
      {n: 318, label: 'held-out test pictures', col: c.other, at: 30},
    ].map((d, i) => (
      <div key={i} style={{position: 'absolute', left: 140 + i * 430, top: 440}}>
        <Counter to={d.n} start={d.at} dur={20} size={92} color={d.col} />
        <Mono size={24} color={c.steel} style={{marginTop: 12}}>{d.label.toUpperCase()}</Mono>
      </div>
    ))}
  </AbsoluteFill>
);

/** Horizontal bar chart with a highlighted winner. */
const Bars: React.FC<{rows: {label: string; v: number; txt: string; win?: boolean; color?: string}[]; max: number; top: number; start?: number}> = ({rows, max, top, start = 0}) => {
  const f = useCurrentFrame();
  return (
    <div style={{position: 'absolute', left: 160, right: 160, top}}>
      {rows.map((r, i) => {
        const k = interpolate(f - start - i * 5, [0, 18], [0, 1], {...clamp, easing: ease});
        const col = r.color ?? (r.win ? c.plastic : c.steel);
        return (
          <div key={i} style={{display: 'flex', alignItems: 'center', height: 74}}>
            <div style={{width: 430, fontFamily: fonts.body, fontSize: 28, color: r.win ? c.text : c.steel, fontWeight: r.win ? 600 : 400}}>{r.label}</div>
            <div style={{flex: 1, position: 'relative', height: 30}}>
              <div style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: `${(r.v / max) * 100 * k}%`, background: col, opacity: r.win ? 0.9 : 0.45, boxShadow: r.win ? `0 0 18px ${col}88` : 'none'}} />
              <Mono size={26} color={r.win ? c.text : c.steel} style={{position: 'absolute', left: `calc(${(r.v / max) * 100 * k}% + 14px)`, top: -1, whiteSpace: 'nowrap', opacity: k}}>{r.txt}</Mono>
            </div>
          </div>
        );
      })}
    </div>
  );
};

/** D6: detector comparison. */
export const DetectorBars: React.FC = () => (
  <AbsoluteFill>
    <Background />
    <Title kicker="D6 · STEP 1 · FIND THE ITEM" title="Small detector, as accurate, 11× faster" />
    <Mono size={22} style={{position: 'absolute', left: 160, top: 330}}>mAP50 · 5-FOLD CROSS-VALIDATION</Mono>
    <Bars top={370} max={1.45} rows={FACTS.detector.map((d) => ({label: d.name, v: d.map, txt: `${d.map.toFixed(3)}  ·  ${d.params} params`, win: d.win}))} />
    <Mono size={22} style={{position: 'absolute', left: 160, top: 560}}>MILLISECONDS PER FRAME (LOWER IS BETTER)</Mono>
    <Bars top={600} max={50} start={20} rows={FACTS.detector.map((d) => ({label: d.name, v: d.ms, txt: `${d.ms} ms`, win: d.win}))} />
    <Tag text="29 BAD BOXES FIXED → THE REAL WIN" start={50} size={26} style={{position: 'absolute', left: 160, top: 830}} />
  </AbsoluteFill>
);

/** D7: classifier on never-seen items. */
export const ClassifierBars: React.FC = () => (
  <AbsoluteFill>
    <Background />
    <Title kicker="D7 · STEP 2 · WHAT MATERIAL?" title="On items no model ever saw" />
    <Mono size={22} style={{position: 'absolute', left: 160, top: 320}}>ACCURACY · 318 PICTURES OF 8 HELD-OUT ITEMS · OWN DATA ONLY</Mono>
    <Bars top={360} max={100} rows={FACTS.classifier.map((d) => ({label: d.name, v: d.acc, txt: `${d.acc} %`, win: d.win}))} />
    <Mono size={22} style={{position: 'absolute', left: 160, top: 690}}>WRONG BIN (LOWER IS SAFER)</Mono>
    <Bars top={730} max={20} start={30} rows={FACTS.classifier.slice(0, 4).map((d) => ({label: d.name, v: d.wrong, txt: d.win ? `0.0–${d.wrong} %` : `${d.wrong} %`, win: d.win, color: d.win ? c.plastic : c.fail}))} />
  </AbsoluteFill>
);

/** D8: live-run funnel. */
export const Funnel: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Background />
      <Title kicker="D8 · LIVE RUNS · 15 DEC" title="64 grasp cycles, every one reviewed" />
      {FACTS.funnel.map((s, i) => {
        const k = interpolate(f - i * 10, [0, 16], [0, 1], {...clamp, easing: ease});
        const w = (s.n / 64) * 1400;
        return (
          <div key={i} style={{position: 'absolute', left: 960 - w / 2, top: 340 + i * 130, width: w * k, height: 96, background: i === 3 ? `${c.plastic}CC` : `rgba(59,227,255,${0.5 - i * 0.1})`, display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '0 26px', boxSizing: 'border-box', overflow: 'hidden'}}>
            <Mono size={26} color={c.text}>{s.label.toUpperCase()}</Mono>
            <div style={{fontFamily: fonts.mono, fontWeight: 700, fontSize: 44, color: c.text}}>{s.n}</div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

/** D9: grasp success by scene type. */
export const SceneBars: React.FC = () => (
  <AbsoluteFill>
    <Background />
    <Title kicker="D9 · WHERE IT BREAKS" title="Grasp success by scene" />
    <Bars top={360} max={1} rows={FACTS.scenes.map((s) => ({label: s.label, v: s.ok / s.of, txt: `${s.ok} / ${s.of}`, win: s.ok / s.of > 0.9, color: s.ok / s.of > 0.6 ? c.plastic : s.ok === 0 ? c.fail : c.other}))} />
    <Mono size={24} color={c.steel} style={{position: 'absolute', left: 160, top: 720}}>
      EVERY TARGET WAS ≤ 33 PX FROM A TRAINING START · FAILURES ARE SCENES THE DEMOS NEVER SHOWED
    </Mono>
  </AbsoluteFill>
);

/** Lower-third tag for footage. */
export const LowerThird: React.FC<{text: string}> = ({text}) => {
  const {width} = useVideoConfig();
  return (
    <div style={{position: 'absolute', left: width > 1500 ? 120 : 80, bottom: 70}}>
      <Tag text={text} size={24} color={c.text} />
    </div>
  );
};

/** All diagrams back to back, for review. */
export const DiagramsReel: React.FC = () => {
  const items: [number, React.ReactNode][] = [
    [120, <ChapterCard index={3} title="Attempt 1" upTo={2} />],
    [150, <OneVsSplit half="both" />],
    [110, <DemoBar />],
    [180, <Pipeline />],
    [110, <DataCounters />],
    [130, <DetectorBars />],
    [150, <ClassifierBars />],
    [110, <Funnel />],
    [110, <SceneBars />],
  ];
  let at = 0;
  return (
    <AbsoluteFill>
      {items.map(([d, el], i) => {
        const from = at;
        at += d;
        return (
          <Sequence key={i} from={from} durationInFrames={d}>
            {el}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
export const REEL_FRAMES = 120 + 150 + 110 + 180 + 110 + 130 + 150 + 110 + 110;
