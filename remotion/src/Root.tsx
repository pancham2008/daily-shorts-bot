import React from "react";
import { Composition } from "remotion";
import { MoneyTrapShort3D, ShortProps } from "./MoneyTrapShort3D";

const defaultProps: ShortProps = {
  durationSec: 40,
  audioUrl: "",
  hookHeadline: "THE $5 LATTE TRAP",
  brandTag: "@PanchamDocs",
  scenes: [
    { scene_type: "hero_closeup", setting: "cafe", narration: "Wait what? That $5 latte costs $7.25.", items: [], startSec: 0, endSec: 12 },
    { scene_type: "receipt_reveal", setting: "cafe", narration: "Look at the hidden cup fee.", items: [["LATTE", "$5.00"], ["HIDDEN FEE", "+$2.25"], ["TOTAL", "$7.25"]], startSec: 12, endSec: 28 },
    { scene_type: "cta_finale", setting: "cafe", narration: "Comment YES or NO!", items: [], startSec: 28, endSec: 40 },
  ],
  captions: [
    {
      text: "THAT $5 LATTE",
      start: 0,
      end: 2.2,
      ends_sentence: false,
      words: [
        { word: "THAT", start: 0, end: 0.6 },
        { word: "$5", start: 0.6, end: 1.3, emphasis: true },
        { word: "LATTE", start: 1.3, end: 2.2 },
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
