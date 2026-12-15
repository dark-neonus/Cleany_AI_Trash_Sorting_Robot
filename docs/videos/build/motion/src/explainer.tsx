// Explainer assembly (docs/videos/explainer_script.md section 6). 1920x1080, 30 fps.
// The timeline is derived from the narration: each section's WAV length (vo.json) sets how long its visuals run.
import React from 'react';
import {AbsoluteFill, Audio, Easing, Img, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import vo from './vo.json';
import {c, fonts, FPS} from './theme';
import {Background, Grain, Mono, Tag, Words} from './ui';
import {ChapterBar, ChapterCard, ClassifierBars, DataCounters, DemoBar, DetectorBars, Funnel, LowerThird, OneVsSplit, Pipeline, SceneBars} from './diagrams';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
type VO = Record<string, {dur: number; subs: {text: string; start: number; end: number}[]}>;
const V = vo as VO;

// ---------- visual building blocks ----------
const grade: React.CSSProperties = {filter: 'saturate(0.88) contrast(1.08) brightness(0.96) hue-rotate(-6deg)'};

/** A 4:3 clip in a framed panel. `x`/`w` let two or four panels share the screen. */
const Clip: React.FC<{id: string; speed?: number; label?: string; x?: number; y?: number; w?: number; from?: number}> = ({id, speed = 1, label, x, y, w = 1160, from = 0}) => {
  const h = (w * 3) / 4;
  const left = x ?? (1920 - w) / 2;
  const top = y ?? (1080 - h) / 2 - 25;
  return (
    <div style={{position: 'absolute', left, top, width: w, height: h, borderRadius: 12, overflow: 'hidden', border: `1px solid ${c.cyan}44`, boxShadow: `0 0 40px ${c.cyan}14`}}>
      <OffthreadVideo src={staticFile(`clips_src/${id}.mp4`)} playbackRate={speed} startFrom={Math.round(from * FPS)} muted style={{width: '100%', height: '100%', objectFit: 'cover', ...grade}} />
      {label && (
        <div style={{position: 'absolute', left: 14, bottom: 14}}>
          <Tag text={label} size={w > 900 ? 22 : 16} color={c.text} />
        </div>
      )}
    </div>
  );
};

/** A still with a slow push-in. */
const Still: React.FC<{src: string; label?: string; dur: number; w?: number; fit?: 'cover' | 'contain'}> = ({src, label, dur, w = 1300, fit = 'cover'}) => {
  const f = useCurrentFrame();
  const s = interpolate(f, [0, dur], [1, 1.07]);
  const h = (w * 3) / 4;
  return (
    <div style={{position: 'absolute', left: (1920 - w) / 2, top: Math.max(70, (1080 - h) / 2 - 25), width: w, height: Math.min(h, 880), borderRadius: 12, overflow: 'hidden', border: `1px solid ${c.cyan}44`, background: c.bg1}}>
      <Img src={staticFile(src)} style={{width: '100%', height: '100%', objectFit: fit, transform: `scale(${s})`, ...grade}} />
      {label && (
        <div style={{position: 'absolute', left: 14, bottom: 14}}>
          <Tag text={label} size={22} color={c.text} />
        </div>
      )}
    </div>
  );
};

/** Full-screen 3D render (already graded). */
const R3D: React.FC<{id: string; labels?: string[]; every?: number}> = ({id, labels, every = 100}) => {
  const f = useCurrentFrame();
  const i = labels ? Math.min(labels.length - 1, Math.floor(f / every)) : -1;
  return (
    <AbsoluteFill>
      <OffthreadVideo src={staticFile(`renders/${id}.mp4`)} muted />
      {labels && (
        <div style={{position: 'absolute', left: 120, top: 160}}>
          <Tag key={i} text={labels[i]} size={34} start={i * every} />
        </div>
      )}
    </AbsoluteFill>
  );
};

/** Big statement lines (problem chapter, lessons). */
const Statement: React.FC<{lines: {t: string; color?: string}[]; every?: number; size?: number}> = ({lines, every = 25, size = 64}) => (
  <AbsoluteFill>
    <Background />
    <div style={{position: 'absolute', left: 160, top: 300, right: 160}}>
      {lines.map((l, i) => (
        <Sequence key={i} from={i * every} layout="none">
          <Words text={l.t} size={size} every={3} color={l.color ?? c.text} style={{marginBottom: 34}} />
        </Sequence>
      ))}
    </div>
  </AbsoluteFill>
);

const Title: React.FC = () => (
  <AbsoluteFill style={{background: 'linear-gradient(180deg, transparent 50%, rgba(7,9,13,0.85) 100%)'}}>
    <div style={{position: 'absolute', left: 120, bottom: 120}}>
      <div style={{fontFamily: fonts.head, fontWeight: 700, fontSize: 150, letterSpacing: '0.14em', color: c.text, textShadow: `0 0 40px ${c.cyan}55`}}>CLEANY</div>
      <Words text="How we taught a robot arm to sort trash" size={44} every={2} color={c.steel} />
      <Mono size={22} style={{marginTop: 18}}>Y. BUGIR · N. PASICHNYK · UCU AI 2026</Mono>
    </div>
  </AbsoluteFill>
);

const EndCard: React.FC = () => (
  <AbsoluteFill style={{background: 'linear-gradient(90deg, rgba(7,9,13,0.92) 0%, rgba(7,9,13,0.6) 55%, transparent 100%)'}}>
    <div style={{position: 'absolute', left: 140, top: 300}}>
      <div style={{fontFamily: fonts.head, fontWeight: 700, fontSize: 120, letterSpacing: '0.14em', color: c.text}}>CLEANY</div>
      <Mono size={28} color={c.text} style={{marginTop: 20}}>github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot</Mono>
      <Mono size={28} color={c.text} style={{marginTop: 10}}>huggingface.co/cleany-ai</Mono>
      <Mono size={22} style={{marginTop: 30}}>Y. BUGIR · N. PASICHNYK · UCU ARTIFICIAL INTELLIGENCE 2026</Mono>
      <Mono size={18} style={{marginTop: 14}}>VOICE: KOKORO-82M (APACHE-2.0) · MUSIC: SEE DESCRIPTION</Mono>
    </div>
    <Img src={staticFile('fig/qr_repo.svg')} style={{position: 'absolute', right: 160, top: 330, width: 300, height: 300, background: '#fff', padding: 16, borderRadius: 12}} />
  </AbsoluteFill>
);

// ---------- the timeline ----------
type Visual = {w?: number; el: (dur: number) => React.ReactNode};
type Step = {chapter?: {index: number; name: string; title: string; upTo: number}; vo?: string; lead?: number; visuals: Visual[]};

const v = (el: (dur: number) => React.ReactNode, w = 1): Visual => ({el, w});

export const STEPS: Step[] = [
  // 0 · intro: 3 s of the arm alone, then the voice
  {vo: 'c0a', lead: 3, visuals: [v(() => <Clip id="E1" label="RUN 1 · 15 DEC · NEVER-SEEN CAN · 1×" />)]},
  {vo: 'c0b', visuals: [v(() => (<><R3D id="R1-Turntable-H" /><Title /></>))]},
  // 1 · problem
  {chapter: {index: 1, name: 'The problem', title: 'The problem', upTo: 1}, vo: 'c1a', visuals: [v(() => <Statement lines={[{t: 'Recyclables in a mixed bin are lost.'}, {t: 'Sorting plants: infrared + air jets.', color: c.steel}, {t: 'Not for an office, a dorm or a kitchen.', color: c.steel}]} every={110} />)]},
  {vo: 'c1b', visuals: [v(() => <Statement lines={[{t: 'Wrong item → whole bin spoiled.', color: c.fail}, {t: 'Missed item → one item lost.', color: c.other}, {t: 'So the robot may always say: not sure.', color: c.cyan}]} every={120} />)]},
  // 2 · the box
  {chapter: {index: 2, name: 'The box', title: 'The box', upTo: 3}, vo: 'c2a', visuals: [v(() => <R3D id="R2-Exploded-H" />)]},
  {vo: 'c2b', visuals: [v(() => <R3D id="R3-Cutaway-H" labels={['SO-101 ARM', 'TOP CAMERA', 'WRIST CAMERA', 'LED LIGHT', 'METAL BIN', 'PLASTIC BIN']} every={100} />)]},
  {vo: 'c2c', visuals: [v(() => (<><R3D id="R4-Doors-H" /><div style={{position: 'absolute', left: 120, top: 160}}><Tag text="ESP32 TRAP DOORS → MIXED BIN" color={c.other} size={34} /></div></>), 0.3), v(() => <Clip id="E6" speed={1.5} label="RUN 1 · 'OTHER' → TRAP DOORS · 1.5×" />, 0.7)]},
  {vo: 'c2d', visuals: [v((d) => <Still src="fig/setup_v3_workspace_labeled.png" dur={d} label="THE REAL BOX" w={1100} fit="contain" />)]},
  // 3 · attempt 1
  {chapter: {index: 3, name: 'Attempt 1', title: 'Attempt 1: one big model', upTo: 2}, vo: 'c3a', visuals: [v((d) => <Still src="fig/setup_clean.jpg" dur={d} label="OCT · OPEN TABLE" w={900} fit="contain" />)]},
  {vo: 'c3b', visuals: [v(() => <OneVsSplit half="left" />, 0.45), v(() => <Clip id="E4" speed={2} label="OCT 20 · WHOLE-TASK ACT · 140 DEMOS · 2×" />, 0.55)]},
  {vo: 'c3c', visuals: [v(() => (<AbsoluteFill><Background /><Clip id="E3" speed={2} w={860} x={80} y={200} label="PLASTIC 9 / 10" /><Clip id="E2" speed={2} w={860} x={980} y={200} label="METAL 8 / 10" /><div style={{position: 'absolute', left: 80, top: 900}}><Tag text="~18 H TRAINING EACH · WHY DID IT FAIL? SEE · GRAB · CARRY?" size={26} color={c.other} /></div></AbsoluteFill>))]},
  {vo: 'c3d', visuals: [v((d) => (<AbsoluteFill><Background /><Still src="fig/yolo_test_ours.jpg" dur={d} w={720} fit="contain" /><div style={{position: 'absolute', right: 120, top: 380, textAlign: 'right'}}><Mono size={24}>DETECTOR TRAINED ON INTERNET PHOTOS</Mono><div style={{fontFamily: fonts.mono, fontSize: 90, color: c.fail}}>0.002</div><Mono size={24} style={{marginTop: 20}}>ON OUR OWN FRAMES</Mono><div style={{fontFamily: fonts.mono, fontSize: 90, color: c.plastic}}>0.870</div></div></AbsoluteFill>))]},
  // 4 · pivot
  {chapter: {index: 4, name: 'The pivot', title: 'The pivot: split the task', upTo: 3}, vo: 'c4a', visuals: [v(() => (<><R3D id="R1-Turntable-H" /><div style={{position: 'absolute', left: 120, top: 160}}><Tag text="CLOSED BOX · OWN LIGHT · FIXED CAMERAS" size={30} /></div></>))]},
  {vo: 'c4b', visuals: [v(() => <DemoBar />)]},
  {vo: 'c4c', visuals: [v(() => <OneVsSplit half="both" />, 0.35), v(() => <Pipeline />, 0.65)]},
  // 5 · data
  {chapter: {index: 5, name: 'Data', title: 'Data', upTo: 5}, vo: 'c5a', visuals: [v(() => <Clip id="E7" speed={4} label="NOV 30 · FIRST BOX RUNS · PICK MODEL v1 · 4×" />)]},
  {vo: 'c5b', visuals: [v(() => <DataCounters />, 0.5), v((d) => <Still src="fig/start_positions.png" dur={d} label="68 FIXED START POSITIONS" w={1200} fit="contain" />, 0.5)]},
  {vo: 'c5c', visuals: [v((d) => <Still src="fig/setup_v3_metal_cans_split.jpg" dur={d} label="GREEN: TRAIN · RED: HELD OUT, NEVER TRAINED ON" w={1100} fit="contain" />)]},
  // 6 · seeing
  {chapter: {index: 6, name: 'Seeing', title: 'Seeing: what is it?', upTo: 5}, vo: 'c6a', visuals: [v((d) => <Still src="fig/front_0.jpg" dur={d} label="TOP CAMERA · DETECTOR BOX · MATERIAL" />, 0.3), v(() => <DetectorBars />, 0.7)]},
  {vo: 'c6b', visuals: [v((d) => <Still src="fig/crops_metal_grid.jpg" dur={d} label="ITEM CROPS → FROZEN DINOv3 → ONE SMALL LAYER" w={1000} fit="contain" />, 0.3), v(() => <ClassifierBars />, 0.7)]},
  {vo: 'c6c', visuals: [v(() => <Clip id="E5" label="PLASTIC 0.53 < 0.60 → MIXED BIN · 1×" />)]},
  // 7 · grasping
  {chapter: {index: 7, name: 'Grasping', title: 'Grasping', upTo: 6}, vo: 'c7a', visuals: [v(() => <Clip id="E1" from={2} label="ACT-DINO · ONLY THE ~3 S GRASP · 1×" />)]},
  {vo: 'c7b', visuals: [v(() => (<AbsoluteFill><Background /><Clip id="E8" w={860} x={80} y={200} label="DIFFUSION POLICY · 13 DEC · 1×" /><Clip id="E9" w={860} x={980} y={200} label="ACT-DINO · 15 DEC · 1×" /></AbsoluteFill>))]},
  // 8 · on the arm
  {chapter: {index: 8, name: 'On the arm', title: 'On the arm', upTo: 7}, vo: 'c8a', visuals: [v(() => (<><Clip id="E15" speed={4} w={1040} label="RUN 5 · 15 DEC · 4×" /><div style={{position: 'absolute', left: 0, right: 0, top: 66, display: 'flex', justifyContent: 'center'}}><Tag text="5 RUNS · 37.5 MIN · 57 ITEMS · 64 GRASPS" size={28} /></div></>))]},
  {vo: 'c8b', visuals: [v(() => <Funnel />)]},
  {vo: 'c8c', visuals: [v(() => <SceneBars />, 0.35), v(() => (<AbsoluteFill><Background /><Clip id="E10" speed={2} w={560} x={390} y={85} label="SINGLE ITEMS 18 / 19" /><Clip id="E13" speed={4} w={560} x={970} y={85} label="PILE 3 / 14" /><Clip id="E11" speed={8} w={560} x={390} y={520} label="CAPS 0 / 16" /><Clip id="E12" speed={2} w={560} x={970} y={520} label="SOCK ON CAN → METAL BIN" /></AbsoluteFill>), 0.65)]},
  // 9 · lessons
  {chapter: {index: 9, name: 'Lessons', title: 'Lessons', upTo: 7}, vo: 'c9a', visuals: [v(() => <Statement lines={[{t: '1 · Split the task.'}, {t: '2 · Frozen features + a tiny head.'}, {t: '3 · Clean data > a bigger model.'}, {t: '4 · A safe way to say "not sure".', color: c.cyan}]} every={85} size={60} />)]},
  {vo: 'c9b', visuals: [v(() => <Statement lines={[{t: 'Next', color: c.cyan}, {t: 'Caps & piles → straight to the doors.', color: c.steel}, {t: 'Record caps, piles, item-on-item demos.', color: c.steel}, {t: 'Laptop → Jetson.', color: c.steel}]} every={70} size={56} />)]},
  {vo: 'c9c', lead: 0, visuals: [v(() => (<><R3D id="R1-Turntable-H" /><EndCard /></>))]},
];

const GAP = 0.6; // s between narration sections
const CHAPTER = 2.6; // s of chapter card before the chapter's first section
const TAIL = 3; // s of end card after the last word

type Placed = {from: number; dur: number; step: Step; voFrom: number};
export const layout = () => {
  const out: Placed[] = [];
  const cards: {from: number; dur: number; ch: NonNullable<Step['chapter']>}[] = [];
  let t = 0;
  STEPS.forEach((s, i) => {
    if (s.chapter) {
      cards.push({from: Math.round(t * FPS), dur: Math.round(CHAPTER * FPS), ch: s.chapter});
      t += CHAPTER;
    }
    const lead = s.lead ?? 0;
    const voDur = s.vo ? V[s.vo].dur : 2;
    const tail = i === STEPS.length - 1 ? TAIL : GAP;
    const dur = lead + voDur + tail;
    out.push({from: Math.round(t * FPS), dur: Math.round(dur * FPS), step: s, voFrom: Math.round((t + lead) * FPS)});
    t += dur;
  });
  return {steps: out, cards, total: Math.round(t * FPS)};
};

const Subs: React.FC<{subs: {text: string; start: number; end: number}[]}> = ({subs}) => {
  const f = useCurrentFrame();
  const t = f / FPS;
  const cur = subs.find((s) => t >= s.start && t < s.end + 0.15);
  if (!cur) return null;
  return (
    <div style={{position: 'absolute', left: 0, right: 0, bottom: 34, display: 'flex', justifyContent: 'center'}}>
      <div style={{fontFamily: fonts.body, fontSize: 38, fontWeight: 500, color: c.text, background: 'rgba(7,9,13,0.72)', padding: '8px 20px', borderRadius: 8, maxWidth: 1500, textAlign: 'center'}}>{cur.text}</div>
    </div>
  );
};

export const Explainer: React.FC<{subtitles?: boolean; music?: string | null}> = ({subtitles = true, music = null}) => {
  const {steps, cards, total} = layout();
  const chapterAt = (frame: number) => {
    let cur = {index: 0, name: 'Intro'};
    for (const cd of cards) if (frame >= cd.from) cur = {index: cd.ch.index, name: cd.ch.name};
    return cur;
  };
  return (
    <AbsoluteFill style={{backgroundColor: c.bg0}}>
      {steps.map((p, i) => {
        const ws = p.step.visuals.map((x) => x.w ?? 1);
        const sum = ws.reduce((a, b) => a + b, 0);
        let acc = 0;
        const ch = chapterAt(p.from);
        return (
          <Sequence key={i} from={p.from} durationInFrames={p.dur}>
            {p.step.visuals.map((vis, k) => {
              const from = Math.round((acc / sum) * p.dur);
              acc += ws[k];
              const to = Math.round((acc / sum) * p.dur);
              return (
                <Sequence key={k} from={from} durationInFrames={to - from}>
                  <AbsoluteFill>
                    <Background />
                    {vis.el(to - from)}
                  </AbsoluteFill>
                </Sequence>
              );
            })}
            {ch.index > 0 && <ChapterBar index={ch.index} name={ch.name} />}
          </Sequence>
        );
      })}
      {cards.map((cd, i) => (
        <Sequence key={`c${i}`} from={cd.from} durationInFrames={cd.dur}>
          <ChapterCard index={cd.ch.index} title={cd.ch.title} upTo={cd.ch.upTo} />
        </Sequence>
      ))}
      {steps.map((p, i) =>
        p.step.vo ? (
          <Sequence key={`a${i}`} from={p.voFrom} durationInFrames={Math.round(V[p.step.vo].dur * FPS) + 2}>
            <Audio src={staticFile(`vo/${p.step.vo}.wav`)} />
            {subtitles && <Subs subs={V[p.step.vo].subs} />}
          </Sequence>
        ) : null,
      )}
      {music && <Audio src={staticFile(music)} volume={(f) => interpolate(f, [0, 60, total - 90, total], [0, 0.12, 0.12, 0], clamp)} />}
      <Grain opacity={0.035} />
    </AbsoluteFill>
  );
};

export const explainerFrames = () => layout().total;
void Easing;
