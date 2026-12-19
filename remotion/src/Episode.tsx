import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type SceneProps = {
  id: string;
  type: "video" | "image" | "title" | string;
  src: string;
  frames: number;
  caption: string;
  loopFrames: number;
  startFrame: number;
};

export type EpisodeProps = {
  fps: number;
  width: number;
  height: number;
  brand: string;
  title: string;
  audio: string;
  scenes: SceneProps[];
};

const GOLD = "#d4af37";
const FADE = 8;

const Caption: React.FC<{text: string}> = ({text}) => {
  const frame = useCurrentFrame();
  const {height, width} = useVideoConfig();
  if (!text) return null;
  const opacity = interpolate(frame, [6, 18], [0, 1], {extrapolateRight: "clamp"});
  const vertical = height > width;
  return (
    <div
      style={{
        position: "absolute",
        left: "6%",
        right: "6%",
        bottom: vertical ? "12%" : "8%",
        textAlign: "center",
        fontFamily: "Georgia, 'Times New Roman', serif",
        fontSize: vertical ? 56 : 52,
        lineHeight: 1.25,
        color: "#fff7e0",
        textShadow: "0 3px 14px rgba(0,0,0,0.9)",
        background: "rgba(0,0,0,0.38)",
        padding: "18px 28px",
        borderRadius: 14,
        opacity,
      }}
    >
      {text}
    </div>
  );
};

const TitleCard: React.FC<{title: string; brand: string}> = ({title, brand}) => {
  const frame = useCurrentFrame();
  const o = interpolate(frame, [0, 20], [0, 1], {extrapolateRight: "clamp"});
  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 40%, #3a2a10 0%, #120c04 80%)",
        justifyContent: "center",
        alignItems: "center",
        padding: "8%",
      }}
    >
      <div style={{color: GOLD, fontSize: 40, letterSpacing: 8, opacity: o, fontFamily: "Georgia, serif"}}>
        {brand.toUpperCase()}
      </div>
      <div
        style={{
          color: "#fff7e0",
          fontSize: 84,
          textAlign: "center",
          marginTop: 30,
          opacity: o,
          fontFamily: "Georgia, serif",
        }}
      >
        {title}
      </div>
    </AbsoluteFill>
  );
};

const SceneBody: React.FC<{scene: SceneProps; title: string; brand: string}> = ({scene, title, brand}) => {
  const frame = useCurrentFrame();
  const fade = interpolate(
    frame,
    [0, FADE, scene.frames - FADE, scene.frames],
    [0, 1, 1, 0],
    {extrapolateLeft: "clamp", extrapolateRight: "clamp"}
  );

  let body: React.ReactNode;
  if (scene.type === "image" && scene.src) {
    const scale = interpolate(frame, [0, scene.frames], [1.0, 1.08], {extrapolateRight: "clamp"});
    body = (
      <AbsoluteFill style={{transform: `scale(${scale})`}}>
        <Img src={staticFile(scene.src)} style={{width: "100%", height: "100%", objectFit: "cover"}} />
      </AbsoluteFill>
    );
  } else if (scene.type === "video" && scene.src) {
    const loopFrames = Math.max(1, scene.loopFrames || scene.frames);
    body = (
      <Loop durationInFrames={loopFrames}>
        <OffthreadVideo
          src={staticFile(scene.src)}
          startFrom={scene.startFrame || 0}
          muted
          style={{width: "100%", height: "100%", objectFit: "cover"}}
        />
      </Loop>
    );
  } else {
    body = <TitleCard title={title} brand={brand} />;
  }

  return (
    <AbsoluteFill style={{opacity: fade, backgroundColor: "#000"}}>
      {body}
      {scene.type !== "title" ? <Caption text={scene.caption} /> : null}
    </AbsoluteFill>
  );
};

export const Episode: React.FC<EpisodeProps> = ({scenes, audio, title, brand}) => {
  let from = 0;
  return (
    <AbsoluteFill style={{backgroundColor: "#000"}}>
      {scenes.map((scene) => {
        const start = from;
        from += scene.frames;
        return (
          <Sequence key={scene.id + "-" + start} from={start} durationInFrames={scene.frames}>
            <SceneBody scene={scene} title={title} brand={brand} />
          </Sequence>
        );
      })}
      {audio ? <Audio src={staticFile(audio)} /> : null}
    </AbsoluteFill>
  );
};
