import React from 'react';
import { Composition } from 'remotion';
import { BlockFrameVideo } from './BlockFrameVideo';
import { CONFIG } from './config';
import { FORMAT_IDS, FORMATS } from './formats';
import { FPS, LENGTH } from './narration';

/** One composition per format, all from the same config: BlockFrame-16x9, -9x16, -1x1 and -4x5. */
export const RemotionRoot: React.FC = () => (
  <>
    {FORMAT_IDS.map((id) => (
      <Composition
        key={id}
        id={`BlockFrame-${id}`}
        component={BlockFrameVideo}
        durationInFrames={LENGTH}
        fps={FPS}
        width={FORMATS[id].width}
        height={FORMATS[id].height}
        defaultProps={{ format: id, style: CONFIG.style }}
      />
    ))}
  </>
);
