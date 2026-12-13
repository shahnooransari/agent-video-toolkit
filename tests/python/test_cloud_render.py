"""tools/cloud_render.py: the rules that keep the GitHub Actions fallback safe in a public repository."""
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import cloud_render  # noqa: E402

WORKFLOW = (ROOT / ".github" / "workflows" / "cloud-render.yml").read_text()


class JobIds(unittest.TestCase):
    def test_the_workflow_accepts_exactly_the_ids_the_tool_makes(self):
        pattern = re.search(r'"\$JOB" =~ (\S+) \]\]', WORKFLOW).group(1)
        shell_re = re.compile(pattern.replace("[0-9]", r"\d"))
        for job in ["20261213-153000-a1b2c3", "20991231-235959-000000"]:
            self.assertTrue(cloud_render.JOB_RE.match(job))
            self.assertTrue(shell_re.fullmatch(job))
        for bad in ["../../etc", "20261213-153000-A1B2C3", "20261213-153000-a1b2c3; id", "", "x" * 30]:
            self.assertFalse(cloud_render.JOB_RE.match(bad))
            self.assertFalse(shell_re.fullmatch(bad))
            with self.assertRaises(cloud_render.RenderError):
                cloud_render.check_job(bad)

    def test_the_workflow_never_puts_event_values_in_a_shell_line(self):
        for line in WORKFLOW.splitlines():
            stripped = line.strip()
            if "${{" in stripped and "github.event" in stripped:
                # only env:, with: and run-name may read the event, never a run: script
                self.assertRegex(stripped, r"^(JOB|REF|run-name|group|ref):", line)

    def test_secrets_reach_only_the_render_step(self):
        before_render = WORKFLOW.split("- name: Render")[0]
        self.assertNotIn("secrets.", before_render)


class ChildEnvironment(unittest.TestCase):
    def test_keys_and_capability_urls_are_not_passed_to_npm(self):
        fake = {"R2_SECRET_ACCESS_KEY": "s", "R2_BUCKET_NAME": "b", "AWS_ACCESS_KEY_ID": "a",
                "MODAL_FLUX2_ENDPOINT_URL": "https://x", "ELEVENLABS_API_KEY": "k", "GITHUB_TOKEN": "t",
                "ACTIONS_RUNTIME_TOKEN": "t", "SOME_PASSWORD": "p", "PATH": "/usr/bin", "HOME": "/root",
                "HTTPS_PROXY": "http://127.0.0.1:1", "SSL_CERT_FILE": "/ca.crt"}
        with mock.patch.dict(os.environ, fake, clear=True):
            env = cloud_render.child_env()
        self.assertEqual(set(env) - {"CI"}, {"PATH", "HOME", "HTTPS_PROXY", "SSL_CERT_FILE"})


class RenderFlags(unittest.TestCase):
    def args(self, script_text, proxy=False, concurrency=4):
        env = {"HTTPS_PROXY": "http://127.0.0.1:1"} if proxy else {}
        with mock.patch.dict(os.environ, env, clear=True):
            return cloud_render.render_args({"script_text": script_text, "concurrency": concurrency})

    def test_flags_go_on_a_single_render_command(self):
        self.assertEqual(self.args("npx remotion render src/index.ts X out/v.mp4"), ["--concurrency=4"])
        with_proxy = self.args("remotion render X out/v.mp4", proxy=True)
        self.assertEqual(with_proxy[0], "--concurrency=4")
        self.assertTrue(with_proxy[1].startswith("--browser-executable=") and
                        with_proxy[1].endswith("chrome-via-proxy.sh"))

    def test_chained_scripts_get_no_flags(self):
        self.assertEqual(self.args("npx remotion render A a.mp4 && npx remotion render B b.mp4", proxy=True), [])
        self.assertEqual(self.args("node scripts/render-shorts.mjs", proxy=True), [])
        self.assertEqual(self.args("remotion render A a.mp4; rm -rf out"), [])


class SubmitRefusals(unittest.TestCase):
    def test_a_project_must_sit_two_folders_below_the_root(self):
        with self.assertRaises(cloud_render.RenderError) as cm:
            cloud_render.submit(ROOT / "examples" / "hello-world" / "src", send=False)
        self.assertIn("two folders below", str(cm.exception))

    def test_unknown_or_unsafe_scripts_are_refused(self):
        with self.assertRaises(cloud_render.RenderError):
            cloud_render.submit(ROOT / "examples" / "hello-world", script="render; id", send=False)
        with self.assertRaises(cloud_render.RenderError):
            cloud_render.submit(ROOT / "examples" / "hello-world", script="no-such-script", send=False)


if __name__ == "__main__":
    unittest.main()
