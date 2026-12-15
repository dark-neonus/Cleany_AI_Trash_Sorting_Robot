// Promo assembly (docs/videos/promo_script.md section 5): footage, 3D, cards and the text overlay on the beat grid.
import React from 'react';
import {AbsoluteFill, Audio, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {PromoData, PromoOverlay, PromoVision} from './promo';
import {bar, beat, c, FPS, fonts} from './theme';
import {Background, Grain} from './ui';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const grade: React.CSSProperties = {filter: 'saturate(0.85) contrast(1.1) brightness(0.95) hue-rotate(-8deg)'};

/** Clip segment: source seconds [a, b] squeezed into the sequence's length. */
type Seg = {id: string; a: number; b: number};

const Vid: React.FC<{seg: Seg; frames: number; style: React.CSSProperties}> = ({seg, frames, style}) => {
  const rate = (seg.b - seg.a) / (frames / FPS);
  return <OffthreadVideo src={staticFile(`clips_src/${seg.id}.mp4`)} startFrom={Math.round(seg.a * FPS)} playbackRate={rate} muted style={{position: 'absolute', ...grade, ...style}} />;
};

/** Vertical hero: centre 540x720 of the 960x720 showcase, x2 → 1080x1440 at y 240. */
const VHero: React.FC<{seg: Seg; frames: number; zoom?: number}> = ({seg, frames, zoom = 1}) => {
  const s = 2 * zoom;
  return (
    <AbsoluteFill>
      <Background />
      <div style={{position: 'absolute', left: 0, top: 240, width: 1080, height: 1440, overflow: 'hidden'}}>
        <Vid seg={seg} frames={frames} style={{width: 960 * s, height: 720 * s, left: -(200 * s) - (1080 * (zoom - 1)) / 2 + 0, top: -(720 * s - 1440) / 2}} />
        {/* hide the clipped status label and wrist-inset sliver on the right edge */}
        <div style={{position: 'absolute', right: 0, top: 0, bottom: 0, width: 170, background: `linear-gradient(90deg, transparent, ${c.bg0} 70%)`}} />
        {/* scrim so the overlay text stays readable over busy footage */}
        <div style={{position: 'absolute', left: 0, right: 0, top: 560, height: 880, background: `linear-gradient(180deg, transparent, ${c.bg0}D9 45%, ${c.bg0}F0)`}} />
      </div>
      <Hud />
    </AbsoluteFill>
  );
};

/** Two clips one above the other, each 1080x960. */
const VHalf: React.FC<{top: Seg; bottom: Seg; frames: number; dimTop?: boolean}> = ({top, bottom, frames, dimTop}) => (
  <AbsoluteFill>
    <Background />
    {[top, bottom].map((seg, i) => (
      <div key={i} style={{position: 'absolute', left: 0, top: i * 960, width: 1080, height: 958, overflow: 'hidden', filter: i === 0 && dimTop ? 'saturate(0.4) brightness(0.8)' : 'none'}}>
        <Vid seg={seg} frames={frames} style={{width: 1440, height: 1080, left: -180, top: -60}} />
      </div>
    ))}
    <div style={{position: 'absolute', left: 0, right: 0, top: 958, height: 2, background: c.cyan, boxShadow: `0 0 12px ${c.cyan}`}} />
  </AbsoluteFill>
);

const Hud: React.FC = () => {
  const f = useCurrentFrame();
  const t = (f / FPS).toFixed(1).padStart(4, '0');
  return (
    <div style={{position: 'absolute', left: 60, top: 250, fontFamily: fonts.mono, fontSize: 22, color: `${c.cyan}CC`, letterSpacing: '0.08em'}}>
      SYS://CLEANY  T+00:{t}
    </div>
  );
};

/** One 3D render, already 1080x1920. */
const R: React.FC<{id: string}> = ({id}) => <OffthreadVideo src={staticFile(`renders/${id}.mp4`)} muted />;

/** White-blue flash for cuts. */
const Flash: React.FC<{at: number; len?: number}> = ({at, len = 6}) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [at, at + 1, at + len], [0, 0.85, 0], clamp);
  return <AbsoluteFill style={{background: '#DFF7FF', opacity: o, pointerEvents: 'none'}} />;
};

export const PromoCut: React.FC<{bpm: number; music?: string | null; musicOffset?: number}> = ({bpm, music = null, musicOffset = 0}) => {
  const B = (n: number, beats = 0) => Math.round((n - 1) * bar(bpm) + beats * beat(bpm));
  const len = (a: number, b: number) => B(b + 1) - B(a); // bars a..b inclusive
  const half = Math.round(bar(bpm) / 2);
  const P6: Seg[] = [
    {id: 'P6a', a: 5, b: 10},
    {id: 'P6b', a: 7, b: 12},
    {id: 'P6c', a: 5, b: 10},
    {id: 'P6d', a: 6, b: 11},
    {id: 'P6e', a: 6, b: 11},
    {id: 'P6f', a: 6, b: 11},
    {id: 'P6g', a: 6, b: 11},
    {id: 'P6h', a: 4, b: 10},
  ];
  return (
    <AbsoluteFill style={{backgroundColor: c.bg0}}>
      {/* 1-2 hook */}
      <Sequence from={B(1)} durationInFrames={len(1, 2)}>
        <VHero seg={{id: 'P1', a: 0, b: 10}} frames={len(1, 2)} zoom={1.15} />
        <Flash at={B(2) - B(1)} len={5} />
      </Sequence>
      {/* 3-4 the box assembles */}
      <Sequence from={B(3)} durationInFrames={len(3, 4)}>
        <R id="R2-Exploded-V" />
        <Flash at={len(3, 4) - 6} len={6} />
      </Sequence>
      {/* 5 then / now, 6 now */}
      <Sequence from={B(5)} durationInFrames={len(5, 5)}>
        <VHalf top={{id: 'P2', a: 1, b: 9}} bottom={{id: 'P3', a: 0, b: 4.5}} frames={len(5, 5)} dimTop />
      </Sequence>
      <Sequence from={B(6)} durationInFrames={len(6, 6)}>
        <VHero seg={{id: 'P3', a: 4.5, b: 9}} frames={len(6, 6)} />
      </Sequence>
      {/* 7-9 data */}
      <Sequence from={B(7)} durationInFrames={len(7, 9)}>
        <PromoData bpm={bpm} />
      </Sequence>
      {/* 10-12 one cycle with a slow-motion grasp */}
      <Sequence from={B(10)} durationInFrames={len(10, 10)}>
        <VHero seg={{id: 'P4', a: 1.5, b: 9.5}} frames={len(10, 10)} />
      </Sequence>
      <Sequence from={B(11)} durationInFrames={len(11, 11)}>
        <VHero seg={{id: 'P4', a: 9.5, b: 10.45}} frames={len(11, 11)} zoom={1.25} />
      </Sequence>
      <Sequence from={B(12)} durationInFrames={len(12, 12)}>
        <VHero seg={{id: 'P4', a: 10.45, b: 19.5}} frames={len(12, 12)} />
      </Sequence>
      {/* 13 not sure → doors */}
      <Sequence from={B(13)} durationInFrames={len(13, 13)}>
        <VHero seg={{id: 'P5', a: 2, b: 7.5}} frames={len(13, 13)} />
      </Sequence>
      {/* 14-15 vision */}
      <Sequence from={B(14)} durationInFrames={len(14, 15)}>
        <PromoVision bpm={bpm} />
      </Sequence>
      {/* 16-19 drop: one success per half bar */}
      {P6.map((seg, i) => (
        <Sequence key={seg.id} from={B(16) + i * half} durationInFrames={i === 7 ? B(20) - (B(16) + i * half) : half}>
          <VHero seg={seg} frames={half} zoom={i % 2 ? 1.1 : 1} />
          {i === 0 && <Flash at={0} len={5} />}
        </Sequence>
      ))}
      {/* 20-21 honest beat */}
      <Sequence from={B(20)} durationInFrames={len(20, 20)}>
        <VHero seg={{id: 'P7', a: 0, b: 80}} frames={len(20, 20)} />
      </Sequence>
      <Sequence from={B(21)} durationInFrames={len(21, 21)}>
        <VHero seg={{id: 'P8', a: 8, b: 21}} frames={len(21, 21)} />
      </Sequence>
      {/* 22-24 end */}
      <Sequence from={B(22)} durationInFrames={len(22, 24)}>
        <R id="R1-Turntable-V" />
      </Sequence>
      {/* text, tags, stats, end card */}
      <PromoOverlay bpm={bpm} />
      <Grain opacity={0.04} />
      {/* hard cut to black on the last beat */}
      <Sequence from={B(24, 3)}>
        <AbsoluteFill style={{background: '#000'}} />
      </Sequence>
      {music && <Audio src={staticFile(music)} startFrom={Math.round(musicOffset * FPS)} />}
    </AbsoluteFill>
  );
};

export const promoFrames = (bpm: number) => Math.round(24 * bar(bpm));
