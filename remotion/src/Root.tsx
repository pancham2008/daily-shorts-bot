import React from "react";
import { Composition } from "remotion";
import { MoneyTrapShort3D, ShortProps } from "./MoneyTrapShort3D";

const defaultProps: ShortProps = {
  durationSec: 40,
  audioUrl: "",
  hookHeadline: "THE $5 LATTE TRAP",
  brandTag: "@PanchamDocs",
  scenes: [
    { narration: "That $5 latte actually costs $7.25.", video_query: "barista pouring latte coffee cup", overlay_type: "none", camera: "zoom_in", items: [], startSec: 0, endSec: 20 },
    { narration: "Comment YES or NO below!", video_query: "person drinking coffee cafe", overlay_type: "cta_subscribe", camera: "zoom_out", items: [], startSec: 20, endSec: 40 },
  ],
  captions: [
    {
      text: "THE $5 LATTE TRAP.",
      start: 0,
      end: 2,
      ends_sentence: true,
      words: [
        { word: "THE", start: 0, end: 0.5 },
        { word: "$5", start: 0.5, end: 1.0, emphasis: true },
        { word: "LATTE", start: 1.0, end: 1.5 },
        { word: "TRAP.", start: 1.5, end: 2.0, emphasis: true },
      ],
    },
  ],
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MoneyTrapShort3D"
      component={MoneyTrapShort3D}
      durationInFrames={1200}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
      calculateMetadata={({ props }) => {
        const fps = 30;
        const frames = Math.max(90, Math.ceil((props.durationSec || 40) * fps));
        return { durationInFrames: frames, fps, width: 1080, height: 1920 };
      }}
    />
  );
};
