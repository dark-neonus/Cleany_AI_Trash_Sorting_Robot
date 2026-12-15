import React from 'react';
import {Composition} from 'remotion';
import {PromoData, PromoOverlay, PromoVision} from './promo';
import {bar, FPS} from './theme';
import {Box3D} from './box3d';
import {DiagramsReel, REEL_FRAMES} from './diagrams';
import {Explainer, explainerFrames} from './explainer';
import {PromoCut, promoFrames} from './promoCut';

const BPM = 128; // replaced by the measured tempo of the chosen track

export const Root: React.FC = () => (
  <>
    <Composition id="PromoOverlay" component={PromoOverlay} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(24 * bar(BPM))} defaultProps={{bpm: BPM}}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(24 * bar(props.bpm))})} />
    <Composition id="PromoData" component={PromoData} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(3 * bar(BPM))} defaultProps={{bpm: BPM}}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(3 * bar(props.bpm))})} />
    <Composition id="PromoVision" component={PromoVision} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(2 * bar(BPM))} defaultProps={{bpm: BPM}}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(2 * bar(props.bpm))})} />
    <Composition id="Promo" component={PromoCut} width={1080} height={1920} fps={FPS} durationInFrames={promoFrames(BPM)} defaultProps={{bpm: BPM, music: null as string | null, musicOffset: 0}}
      calculateMetadata={({props}) => ({durationInFrames: promoFrames(props.bpm)})} />
    <Composition id="Explainer" component={Explainer} width={1920} height={1080} fps={FPS} durationInFrames={explainerFrames()} defaultProps={{subtitles: true, music: null as string | null}} />
    <Composition id="DiagramsReel" component={DiagramsReel} width={1920} height={1080} fps={FPS} durationInFrames={REEL_FRAMES} />
    {/* 3D shots (promo 9:16 and explainer 16:9); durations in frames at 30 fps */}
    <Composition id="R1-Turntable-V" component={Box3D} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(3 * bar(BPM))} defaultProps={{shot: 'turntable' as const}} />
    <Composition id="R2-Exploded-V" component={Box3D} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(2 * bar(BPM))} defaultProps={{shot: 'exploded' as const}} />
    <Composition id="R4-Doors-V" component={Box3D} width={1080} height={1920} fps={FPS} durationInFrames={45} defaultProps={{shot: 'doors' as const}} />
    <Composition id="R1-Turntable-H" component={Box3D} width={1920} height={1080} fps={FPS} durationInFrames={7 * FPS} defaultProps={{shot: 'turntable' as const, yawSpan: 0.9}} />
    <Composition id="R2-Exploded-H" component={Box3D} width={1920} height={1080} fps={FPS} durationInFrames={8 * FPS} defaultProps={{shot: 'exploded' as const}} />
    <Composition id="R3-Cutaway-H" component={Box3D} width={1920} height={1080} fps={FPS} durationInFrames={20 * FPS}
      defaultProps={{shot: 'cutaway' as const, highlight: ['arm', 'camera', 'camera', 'led', 'bins', 'bins'], highlightEvery: 100}} />
    <Composition id="R4-Doors-H" component={Box3D} width={1920} height={1080} fps={FPS} durationInFrames={4 * FPS} defaultProps={{shot: 'doors' as const}} />
  </>
);
