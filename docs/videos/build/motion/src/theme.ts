import {loadFont as loadGrotesk} from '@remotion/google-fonts/SpaceGrotesk';
import {loadFont as loadInter} from '@remotion/google-fonts/Inter';
import {loadFont as loadMono} from '@remotion/google-fonts/JetBrainsMono';

export const fonts = {
  head: loadGrotesk('normal', {weights: ['500', '600', '700'], subsets: ['latin']}).fontFamily,
  body: loadInter('normal', {weights: ['400', '500', '600'], subsets: ['latin']}).fontFamily,
  mono: loadMono('normal', {weights: ['400', '500', '700'], subsets: ['latin']}).fontFamily,
};

// docs/videos/README.md → Visual style
export const c = {
  bg0: '#07090D',
  bg1: '#0D131B',
  text: '#E8F1FA',
  steel: '#8A9BB0',
  cyan: '#3BE3FF',
  metal: '#4C9BFF',
  plastic: '#3DF5B0',
  other: '#FFB547',
  fail: '#FF4D6A',
};

export const FPS = 30;

/** Frames of one bar / one beat at the given tempo (4/4). */
export const bar = (bpm: number) => (FPS * 240) / bpm;
export const beat = (bpm: number) => (FPS * 60) / bpm;
