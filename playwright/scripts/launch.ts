/**
 * Chromium for the recording scripts: Playwright's own build when it is installed, else the machine's Chrome.
 *
 * A Claude Code cloud session has Chrome (and a newer Playwright's browsers) but not the build this package's
 * Playwright looks for, so `chromium.launch()` alone fails there with "Executable doesn't exist". On a machine
 * where `npx playwright install chromium` has run, the first launch succeeds and nothing changes.
 */
import { chromium, Browser, LaunchOptions } from 'playwright';

export async function launchChromium(options: LaunchOptions = {}): Promise<Browser> {
  try {
    return await chromium.launch(options);
  } catch (own) {
    try {
      return await chromium.launch({ ...options, channel: 'chrome' });
    } catch {
      throw own;
    }
  }
}
