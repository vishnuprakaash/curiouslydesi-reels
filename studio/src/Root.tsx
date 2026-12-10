import { Composition, staticFile } from "remotion";
import { Reel, ReelProps } from "./Reel";
import { FPS, W, H } from "./theme";

export const RemotionRoot = () => (
  <Composition
    id="Reel"
    component={Reel}
    fps={FPS}
    width={W}
    height={H}
    durationInFrames={300}
    defaultProps={{ plan: null } as ReelProps}
    calculateMetadata={async ({ props }) => {
      const plan = props.plan ?? (await (await fetch(staticFile("plan.json"))).json());
      return { durationInFrames: Math.round(plan.T * FPS), props: { ...props, plan } };
    }}
  />
);
