// Promo (docs/videos/promo_script.md): 1080x1920, 24 bars. Times are in bars so a new BPM only changes `bpm`.
import React from 'react';
import {AbsoluteFill, Easing, Img, interpolate, random, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {bar, beat, c, fonts} from './theme';
import {Background, Counter, Mono, ScanLine, Tag, Words} from './ui';

export type PromoProps = {bpm: number};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Bar n (1-based) → first frame. */
const B = (bpm: number, n: number, beats = 0) => Math.round((n - 1) * bar(bpm) + beats * beat(bpm));

// Safe zone for TikTok / Reels UI: x 80..940, y 220..1500.
const SAFE_X = 80;
const SAFE_W = 860;

const Caption: React.FC<{y: number; children: React.ReactNode; align?: 'left' | 'center'}> = ({y, children, align = 'left'}) => (
  <div style={{position: 'absolute', left: SAFE_X, width: SAFE_W, top: y, textAlign: align}}>{children}</div>
);

/** All text, tags and stats of the promo on a transparent canvas, laid over the footage track. */
export const PromoOverlay: React.FC<PromoProps> = ({bpm}) => {
  const b = beat(bpm);
  const S: React.FC<{from: number; to: number; children: React.ReactNode}> = ({from, to, children}) => (
    <Sequence from={B(bpm, from)} durationInFrames={B(bpm, to + 1) - B(bpm, from)} layout="none">
      {children}
    </Sequence>
  );
  return (
    <AbsoluteFill>
      {/* 1-2 hook */}
      <S from={1} to={1}>
        <Caption y={1240}>
          <Words text="THIS BOX SORTS TRASH." every={Math.round(b)} size={96} />
        </Caption>
      </S>
      <S from={2} to={2}>
        <Caption y={1240}>
          <Words text="BY ITSELF." every={4} size={120} color={c.cyan} />
        </Caption>
        <Caption y={300}>
          <Tag text="[ METAL · 0.98 ]" color={c.metal} start={2} size={44} />
        </Caption>
      </S>
      {/* 3-4 the box, call-outs on beats */}
      <S from={3} to={4}>
        {['SO-101 ARM', 'TOP CAMERA', 'WRIST CAMERA', 'ESP32 TRAP DOORS', 'LED LIGHT'].map((t, i) => (
          <Caption key={t} y={300 + i * 92}>
            <Tag text={t} start={Math.round((i < 2 ? i * 2 : 4 + (i - 2) * 1.33) * b)} size={36} />
          </Caption>
        ))}
      </S>
      {/* 5-6 then / now */}
      <S from={5} to={5}>
        <Caption y={240}>
          <Tag text="OCT · AN ARM ON A TABLE" color={c.steel} size={34} />
        </Caption>
        <Caption y={1200}>
          <Tag text="DEC · A SORTING MACHINE" start={Math.round(2 * b)} size={34} />
        </Caption>
      </S>
      <S from={6} to={6}>
        <Caption y={1240}>
          <Words text="3 MONTHS. 2 STUDENTS." every={Math.round(b)} size={96} />
        </Caption>
      </S>
      {/* 10-13 the sort */}
      {(
        [
          [10, 'IT SEES.'],
          [11, 'IT GRABS.'],
          [12, 'IT SORTS.'],
        ] as const
      ).map(([n, t]) => (
        <S key={n} from={n} to={n}>
          <Caption y={1260}>
            <Words text={t} every={3} size={132} />
          </Caption>
        </S>
      ))}
      <S from={12} to={12}>
        <Caption y={1420}>
          <Tag text="[ METAL BIN ]" color={c.metal} start={Math.round(2 * b)} size={38} />
        </Caption>
      </S>
      <S from={13} to={13}>
        <Caption y={300}>
          <Tag text="[ OTHER · 0.96 ]" color={c.other} size={44} />
        </Caption>
        <Caption y={1240}>
          <Words text="NOT SURE? TRAP DOORS." every={Math.round(b / 2)} size={96} colors={{'TRAP': c.other, 'DOORS.': c.other}} />
        </Caption>
      </S>
      {/* 16-19 stats on the drop */}
      {(
        [
          [16, '83', '%', 'MATERIAL ACCURACY ON NEVER-SEEN ITEMS', c.text, 0],
          [17, '0.6', '%', 'WRONG BIN, AT MOST', c.plastic, 1],
          [18, '56 / 57', '', 'DECISIONS RIGHT OR SAFE', c.text, 0],
          [19, '18 / 19', '', 'SINGLE BOTTLES, CANS, JUGS PICKED', c.text, 0],
        ] as const
      ).map(([n, big, suf, label, color]) => (
        <S key={n} from={n} to={n}>
          <Stat big={big} suffix={suf} label={label} color={color} />
        </S>
      ))}
      {/* 20-21 honest beat */}
      <S from={20} to={20}>
        <Caption y={1240}>
          <Tag text="BOTTLE CAPS: 0 / 16" color={c.fail} size={64} />
        </Caption>
      </S>
      <S from={21} to={21}>
        <Caption y={1240}>
          <Words text="STILL LEARNING." every={4} size={120} color={c.other} />
        </Caption>
      </S>
      {/* 22-24 end card over the 3D turntable */}
      <S from={22} to={24}>
        <EndCard bpm={bpm} />
      </S>
    </AbsoluteFill>
  );
};

const Stat: React.FC<{big: string; suffix: string; label: string; color: string}> = ({big, suffix, label, color}) => {
  const f = useCurrentFrame();
  const m = big.match(/^([\d.]+)( \/ \d+)?$/);
  const num = m ? parseFloat(m[1]) : 0;
  const decimals = m && m[1].includes('.') ? m[1].split('.')[1].length : 0;
  const scale = interpolate(f, [0, 4, 8], [1.25, 0.97, 1], {...clamp, easing: Easing.out(Easing.cubic)});
  return (
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 62%, rgba(7,9,13,0.78) 0%, rgba(7,9,13,0.35) 55%, transparent 80%)'}}>
      <Caption y={980} align="center">
        <div style={{transform: `scale(${scale})`, display: 'flex', justifyContent: 'center', alignItems: 'baseline'}}>
          <Counter to={num} dur={10} decimals={decimals} size={240} color={color} />
          <div style={{fontFamily: fonts.mono, fontWeight: 700, fontSize: 240, color, letterSpacing: '-0.04em'}}>
            {m?.[2] ?? ''}
            {suffix}
          </div>
        </div>
        <Mono size={36} color={c.text} style={{marginTop: 18}}>
          {label}
        </Mono>
      </Caption>
    </AbsoluteFill>
  );
};

const EndCard: React.FC<PromoProps> = ({bpm}) => {
  const f = useCurrentFrame();
  const br = bar(bpm);
  const word = 'CLEANY';
  const dim = interpolate(f, [0, 10], [0, 0.55], clamp);
  return (
    <AbsoluteFill style={{background: `linear-gradient(180deg, rgba(7,9,13,${dim}) 0%, transparent 35%, transparent 55%, rgba(7,9,13,${dim + 0.2}) 85%)`}}>
      <Caption y={300} align="center">
        <div style={{fontFamily: fonts.head, fontWeight: 700, fontSize: 168, letterSpacing: '0.18em', color: c.text, textShadow: `0 0 40px ${c.cyan}55`}}>
          {word.split('').map((ch, i) => {
            const t = f - i * 3;
            return (
              <span key={i} style={{opacity: interpolate(t, [0, 4], [0, 1], clamp), color: interpolate(t, [0, 6], [0, 1], clamp) < 1 ? c.cyan : c.text}}>
                {ch}
              </span>
            );
          })}
        </div>
      </Caption>
      <Sequence from={Math.round(br)} layout="none">
        <Caption y={1200} align="center">
          <Words
            text="METAL. PLASTIC. NOT SURE? MIXED BIN."
            every={4}
            size={58}
            colors={{'METAL.': c.metal, 'PLASTIC.': c.plastic, 'MIXED': c.other, 'BIN.': c.other}}
            style={{textAlign: 'center'}}
          />
        </Caption>
      </Sequence>
      <Sequence from={Math.round(2 * br)} layout="none">
        <Caption y={1370} align="center">
          <div style={{opacity: interpolate(f - Math.round(2 * br), [0, 6], [0, 1], clamp)}}>
            <Mono size={28} color={c.text}>
              Y. BUGIR · N. PASICHNYK · UCU AI 2026
            </Mono>
            <Mono size={24} style={{marginTop: 10}}>
              github.com/dark-neonus/Cleany_AI_Trash_Sorting_Robot
            </Mono>
          </div>
        </Caption>
      </Sequence>
    </AbsoluteFill>
  );
};

/** Bars 7-9: dataset counters over a wall of real item crops. Opaque, 3 bars. */
export const PromoData: React.FC<PromoProps> = ({bpm}) => {
  const f = useCurrentFrame();
  const br = bar(bpm);
  const b = beat(bpm);
  const crops = React.useMemo(() => {
    const names: string[] = [];
    for (const cl of ['metal', 'plastic', 'other']) for (let i = 0; i < 32; i++) names.push(`${cl}_${String(i).padStart(2, '0')}`);
    return names.sort((a, z) => random(a) - random(z));
  }, []);
  const cols = 8;
  const cw = 1080 / cols;
  const ch = cw * 1.25;
  const scroll = (f * 2.2) % (ch * 2);
  const inBar3 = f >= 2 * br;
  return (
    <AbsoluteFill>
      <Background />
      <AbsoluteFill style={{opacity: inBar3 ? 0.12 : 0.28, filter: 'saturate(0.55) hue-rotate(-12deg) brightness(0.9)'}}>
        {crops.concat(crops).map((n, i) => (
          <Img
            key={i}
            src={staticFile(`crops/${n}.jpg`)}
            style={{position: 'absolute', width: cw - 4, height: ch - 4, left: (i % cols) * cw + 2, top: Math.floor(i / cols) * ch - scroll + 2, objectFit: 'cover'}}
          />
        ))}
      </AbsoluteFill>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 55%, rgba(7,9,13,0.85) 0%, rgba(7,9,13,0.4) 70%)'}} />
      {/* bar 7 */}
      <Sequence durationInFrames={Math.round(br)} layout="none">
        <Caption y={720} align="center">
          <Counter to={376} dur={Math.round(br * 0.6)} size={300} />
          <Mono size={40} color={c.text}>PICK DEMOS, RECORDED BY HAND</Mono>
        </Caption>
      </Sequence>
      {/* bar 8: frames on beat 1, start positions on beat 3 */}
      <Sequence from={Math.round(br)} durationInFrames={Math.round(br)} layout="none">
        <Caption y={330} align="center">
          <Counter to={64650} dur={Math.round(b * 1.5)} size={170} />
          <Mono size={40} color={c.text}>FRAMES</Mono>
        </Caption>
        <Sequence from={Math.round(2 * b)} layout="none">
          <StartPositions />
          <Caption y={1330} align="center">
            <Counter to={68} dur={Math.round(b)} size={150} color={c.cyan} />
            <Mono size={40} color={c.text}>START POSITIONS</Mono>
          </Caption>
        </Sequence>
      </Sequence>
      {/* bar 9: held-out items light up in amber */}
      <Sequence from={Math.round(2 * br)} layout="none">
        <HeldOut />
      </Sequence>
    </AbsoluteFill>
  );
};

const StartPositions: React.FC = () => {
  const f = useCurrentFrame();
  const reveal = interpolate(f, [0, 10], [0, 100], clamp);
  return (
    <div style={{position: 'absolute', left: 90, top: 640, width: 900, height: 600, clipPath: `inset(0 ${100 - reveal}% 0 0)`}}>
      <Img
        src={staticFile('fig/start_positions.png')}
        style={{width: '100%', height: '100%', objectFit: 'contain', filter: `invert(1) sepia(1) saturate(6) hue-rotate(150deg) brightness(1.1) drop-shadow(0 0 6px ${c.cyan})`, mixBlendMode: 'screen'}}
      />
    </div>
  );
};

const HeldOut: React.FC = () => {
  const f = useCurrentFrame();
  const items = ['m-hell-peach-lemon', 'm-hex-key-m10', 'm-nonstop-boost', 'p-1886', 'c-yellow-plain', 'o-cat-paw-glove', 'o-spring-clamp', 'o-tape-roll'];
  return (
    <AbsoluteFill>
      {items.map((o, i) => {
        const t = f - i * 2;
        const x = 70 + (i % 2) * 480;
        const y = 300 + Math.floor(i / 2) * 250;
        return (
          <div
            key={o}
            style={{
              position: 'absolute',
              left: x,
              top: y,
              width: 460,
              height: 230,
              border: `2px solid ${c.other}`,
              boxShadow: `0 0 18px ${c.other}66`,
              opacity: interpolate(t, [0, 4], [0, 1], clamp),
              overflow: 'hidden',
            }}
          >
            <Img src={staticFile(`test/${o}.jpg`)} style={{width: '100%', height: '100%', objectFit: 'cover', filter: 'saturate(0.7) brightness(0.85)'}} />
          </div>
        );
      })}
      <Caption y={1340} align="center">
        <Counter to={318} dur={14} size={150} color={c.other} />
        <Mono size={36} color={c.text}>TEST PICTURES OF NEVER-SEEN ITEMS</Mono>
      </Caption>
    </AbsoluteFill>
  );
};

/** Bars 14-15: detector boxes, then the DINOv3 embedding stream. Opaque, 2 bars. */
export const PromoVision: React.FC<PromoProps> = ({bpm}) => {
  const f = useCurrentFrame();
  const br = bar(bpm);
  const b = beat(bpm);
  const img = f < b * 2 ? 'front_0' : f < br ? 'front_1' : 'front_2';
  const zoom = f >= br ? interpolate(f - br, [0, br], [1, 1.6], {...clamp, easing: Easing.in(Easing.cubic)}) : 1;
  return (
    <AbsoluteFill>
      <Background />
      <div
        style={{
          position: 'absolute',
          left: 40,
          top: 520,
          width: 1000,
          height: 750,
          borderRadius: 12,
          overflow: 'hidden',
          border: `1px solid ${c.cyan}55`,
          boxShadow: `0 0 40px ${c.cyan}22`,
        }}
      >
        <Img src={staticFile(`fig/${img}.jpg`)} style={{width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${zoom})`, filter: 'saturate(0.85) contrast(1.08) brightness(0.9) hue-rotate(-6deg)'}} />
        <ScanLine start={0} dur={Math.round(b * 2)} height={750} />
        <ScanLine start={Math.round(b * 2)} dur={Math.round(b * 2)} height={750} />
      </div>
      <Sequence durationInFrames={Math.round(br)} layout="none">
        <Caption y={330}>
          <Tag text="YOLO26n · 4 ms" size={60} />
        </Caption>
        <Caption y={1320}>
          <Mono size={34}>1 CLASS: "ITEM" · 2.5 M PARAMS · mAP50 0.98</Mono>
        </Caption>
      </Sequence>
      <Sequence from={Math.round(br)} layout="none">
        <Embedding />
        <Caption y={330}>
          <Tag text="DINOv3 + LINEAR PROBE" size={56} color={c.plastic} />
        </Caption>
      </Sequence>
    </AbsoluteFill>
  );
};

const Embedding: React.FC = () => {
  const f = useCurrentFrame();
  const rows = 14;
  return (
    <div style={{position: 'absolute', left: 60, top: 1300, width: 960, height: 420, overflow: 'hidden', maskImage: 'linear-gradient(180deg, transparent, black 20%, black 80%, transparent)'}}>
      {Array.from({length: rows}).map((_, r) => (
        <div key={r} style={{fontFamily: fonts.mono, fontSize: 26, color: r % 3 === 0 ? c.cyan : c.steel, whiteSpace: 'nowrap', transform: `translateX(${-((f * (6 + r)) % 400)}px)`, opacity: 0.85}}>
          {Array.from({length: 14})
            .map((__, k) => (random(`e${r}-${k}-${Math.floor(f / 2)}`) * 2 - 1).toFixed(3).padStart(6, ' '))
            .join('  ')}
        </div>
      ))}
      <Mono size={24} style={{position: 'absolute', right: 0, bottom: 10, color: c.text}}>
        768-D CLS EMBEDDING → METAL / PLASTIC / OTHER
      </Mono>
    </div>
  );
};
