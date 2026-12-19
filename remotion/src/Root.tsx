import React from "react";
import {Composition} from "remotion";
import {Episode, EpisodeProps} from "./Episode";

const defaultProps: EpisodeProps = {
  fps: 30,
  width: 1920,
  height: 1080,
  brand: "RemenJawa",
  title: "Judul Episode",
  audio: "",
  scenes: [{id: "00", type: "title", src: "", frames: 150, caption: "", loopFrames: 0, startFrame: 0}],
};

export const Root: React.FC = () => (
  <Composition
    id="Episode"
    component={Episode}
    durationInFrames={150}
    fps={30}
    width={1920}
    height={1080}
    defaultProps={defaultProps}
    calculateMetadata={({props}) => ({
      durationInFrames: Math.max(
        1,
        props.scenes.reduce((sum, s) => sum + s.frames, 0)
      ),
      fps: props.fps,
      width: props.width,
      height: props.height,
    })}
  />
);
