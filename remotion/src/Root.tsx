import React from "react";
import { Composition } from "remotion";
import { MoneyTrapShort3D, ShortProps } from "./MoneyTrapShort3D";

const defaultProps: ShortProps = {
  durationSec: 40,
  audioUrl: "",
  hookHeadline: "HIDDEN MONEY TRAP",
  brandTag: "@PanchamDocs",
  scenes: [
    { visual: "puppet_hook", env: "store", camera: "zoom_in", items: [], startSec: 0, endSec: 8 },
    { visual: "phone_trap", env: "apartment", camera: "pan_right", items: [["DEAL", "$19"], ["AUTO-RENEW", "ON"], ["HIDDEN FEE", "+$11"]], startSec: 8, endSec: 18 },
    { visual: "dynamic_bars", env: "city_night", camera: "zoom_in", items: [["LISTED", "$19"], ["FEE", "+$11"], ["TOTAL", "$30"]], startSec: 18, endSec: 30 },
    { visual: "cta_finale", env: "city_night", camera: "zoom_out", items: [], startSec: 30, endSec: 40 },
  ],
  captions: [
    {
      text: "THE $30 TRAP.",
      start: 0,
      end: 2,
      ends_sentence: true,
      words: [
        { word: "THE", start: 0, end: 0.6 },
        { word: "$30", start: 0.6, end: 1.3, emphasis: true },
        { word: "TRAP.", start: 1.3, end: 2.0, emphasis: true },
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
