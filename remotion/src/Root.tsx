import React from "react";
import { Composition } from "remotion";
import { MoneyTrapShort3D, ShortProps } from "./MoneyTrapShort3D";

const defaultProps: ShortProps = {
  durationSec: 40,
  audioUrl: "",
  hookHeadline: "HIDDEN MONEY TRAP",
  brandTag: "@PanchamDocs",
  scenes: [
    { visual: "puppet_hook", env: "store", camera: "zoom_in", items: [] },
    { visual: "dynamic_bars", env: "city_night", camera: "pan_right", items: [["BASE", "$20"], ["FEE", "+$9"], ["TOTAL", "$29"]] },
    { visual: "hero_shield", env: "apartment", camera: "zoom_out", items: [] },
  ],
  captions: [
    {
      text: "THE HIDDEN TRAP",
      start: 0,
      end: 2,
      words: [
        { word: "THE", start: 0, end: 0.6 },
        { word: "HIDDEN", start: 0.6, end: 1.3 },
        { word: "TRAP", start: 1.3, end: 2.0 },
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
