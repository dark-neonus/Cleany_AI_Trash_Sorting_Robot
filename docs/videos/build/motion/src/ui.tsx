import React from 'react';
import {AbsoluteFill, Easing, interpolate, random, useCurrentFrame} from 'remotion';
import {c, fonts} from './theme';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Dark gradient, faint 40 px grid, light grain. */
export const Background: React.FC<{grid?: boolean}> = ({grid = true}) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{background: `linear-gradient(180deg, ${c.bg0} 0%, ${c.bg1} 100%)`}}>
      {grid && (
        <AbsoluteFill
          style={{
            backgroundImage:
              'linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)',
            backgroundSize: '40px 40px',
            backgroundPosition: `0 ${(f * 0.3) % 40}px`,
          }}
        />
      )}
      <Grain />
    </AbsoluteFill>
  );
};

/** Animated film grain via an SVG turbulence filter, reseeded each frame. */
export const Grain: React.FC<{opacity?: number}> = ({opacity = 0.05}) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{opacity, mixBlendMode: 'overlay', pointerEvents: 'none'}}>
      <svg width="100%" height="100%">
        <filter id={`g${f % 8}`}>
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={f % 8} />
        </filter>
        <rect width="100%" height="100%" filter={`url(#g${f % 8})`} />
      </svg>
    </AbsoluteFill>
  );
};

/** Text that appears word by word, one word every `every` frames, each word rising 12 px. */
export const Words: React.FC<{
  text: string;
  start?: number;
  every?: number;
  size?: number;
  color?: string;
  font?: string;
  weight?: number;
  colors?: Record<string, string>;
  style?: React.CSSProperties;
}> = ({text, start = 0, every = 4, size = 84, color = c.text, font = fonts.head, weight = 600, colors = {}, style}) => {
  const f = useCurrentFrame();
  return (
    <div style={{fontFamily: font, fontSize: size, fontWeight: weight, color, letterSpacing: '-0.02em', lineHeight: 1.05, ...style}}>
      {text.split(' ').map((w, i) => {
        const t = f - start - i * every;
        const o = interpolate(t, [0, 5], [0, 1], clamp);
        const y = interpolate(t, [0, 7], [12, 0], {...clamp, easing: Easing.out(Easing.cubic)});
        return (
          <span key={i} style={{display: 'inline-block', opacity: o, transform: `translateY(${y}px)`, marginRight: '0.25em', color: colors[w] ?? color}}>
            {w}
          </span>
        );
      })}
    </div>
  );
};

/** Mono HUD tag like `[ METAL · 0.98 ]`, typed in character by character. */
export const Tag: React.FC<{text: string; color?: string; start?: number; size?: number; style?: React.CSSProperties}> = ({
  text,
  color = c.cyan,
  start = 0,
  size = 34,
  style,
}) => {
  const f = useCurrentFrame();
  const n = Math.floor(interpolate(f - start, [0, 8], [0, text.length], clamp));
  if (f < start) return null;
  return (
    <div
      style={{
        fontFamily: fonts.mono,
        fontSize: size,
        fontWeight: 500,
        color,
        padding: '8px 16px',
        border: `1px solid ${color}66`,
        background: 'rgba(7,9,13,0.72)',
        boxShadow: `0 0 16px ${color}33`,
        display: 'inline-block',
        whiteSpace: 'pre',
        ...style,
      }}
    >
      {text.slice(0, n)}
      {n < text.length && <span style={{opacity: 0.6}}>▌</span>}
    </div>
  );
};

/** Number that counts up digit-style from 0 to `to` between frames `start` and `start + dur`. */
export const Counter: React.FC<{to: number; start?: number; dur?: number; size?: number; color?: string; decimals?: number; suffix?: string}> = ({
  to,
  start = 0,
  dur = 20,
  size = 220,
  color = c.text,
  decimals = 0,
  suffix = '',
}) => {
  const f = useCurrentFrame();
  const v = interpolate(f - start, [0, dur], [0, to], {...clamp, easing: Easing.out(Easing.quad)});
  const s = v.toLocaleString('en-US', {minimumFractionDigits: decimals, maximumFractionDigits: decimals});
  return (
    <div style={{fontFamily: fonts.mono, fontWeight: 700, fontSize: size, color, letterSpacing: '-0.04em', lineHeight: 1, textShadow: `0 0 30px ${c.cyan}33`}}>
      {s}
      {suffix}
    </div>
  );
};

/** Four HUD corner brackets around a box, snapping in from 30 px further out. */
export const Brackets: React.FC<{x: number; y: number; w: number; h: number; color?: string; start?: number; len?: number}> = ({
  x,
  y,
  w,
  h,
  color = c.cyan,
  start = 0,
  len = 36,
}) => {
  const f = useCurrentFrame();
  if (f < start) return null;
  const k = interpolate(f - start, [0, 6], [30, 0], {...clamp, easing: Easing.out(Easing.back(2))});
  const s: React.CSSProperties = {position: 'absolute', width: len, height: len, borderColor: color, borderStyle: 'solid', filter: `drop-shadow(0 0 6px ${color})`};
  return (
    <>
      <div style={{...s, left: x - k, top: y - k, borderWidth: '3px 0 0 3px'}} />
      <div style={{...s, left: x + w - len + k, top: y - k, borderWidth: '3px 3px 0 0'}} />
      <div style={{...s, left: x - k, top: y + h - len + k, borderWidth: '0 0 3px 3px'}} />
      <div style={{...s, left: x + w - len + k, top: y + h - len + k, borderWidth: '0 3px 3px 0'}} />
    </>
  );
};

/** A horizontal cyan scan line sweeping top → bottom over `dur` frames. */
export const ScanLine: React.FC<{start?: number; dur?: number; height?: number}> = ({start = 0, dur = 14, height = 1920}) => {
  const f = useCurrentFrame();
  const t = f - start;
  if (t < 0 || t > dur) return null;
  const y = interpolate(t, [0, dur], [0, height], {easing: Easing.inOut(Easing.cubic)});
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        top: y - 2,
        height: 3,
        background: c.cyan,
        boxShadow: `0 0 24px 6px ${c.cyan}88`,
      }}
    />
  );
};

/** Small mono label. */
export const Mono: React.FC<{children: React.ReactNode; size?: number; color?: string; style?: React.CSSProperties}> = ({children, size = 30, color = c.steel, style}) => (
  <div style={{fontFamily: fonts.mono, fontSize: size, color, letterSpacing: '0.06em', ...style}}>{children}</div>
);

export const fade = (f: number, a: number, b: number, inF = 5, outF = 5) =>
  interpolate(f, [a, a + inF, b - outF, b], [0, 1, 1, 0], clamp);

export const jitter = (seed: string, amp: number) => (random(seed) - 0.5) * amp;
