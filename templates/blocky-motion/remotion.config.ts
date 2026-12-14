import { Config } from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);

// A cloud session can point Remotion at scripts/cloud/chrome-via-proxy.sh, which lets Chrome fetch remote
// assets through the session's proxy. This template loads nothing remote, so it renders without it.
if (process.env.REMOTION_BROWSER_EXECUTABLE) {
  Config.setBrowserExecutable(process.env.REMOTION_BROWSER_EXECUTABLE);
}
