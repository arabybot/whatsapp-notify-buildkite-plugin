"""The hook as the Buildkite agent runs it, against a stand-in for ArabyBot's API."""
import http.server
import json
import os
import pathlib
import subprocess
import tempfile
import threading
import unittest

HOOK = pathlib.Path(__file__).resolve().parent.parent / "hooks" / "pre-exit"
BUILD = {
    "BUILDKITE_COMMAND_EXIT_STATUS": "1", "BUILDKITE_ORGANIZATION_SLUG": "nile", "BUILDKITE_PIPELINE_SLUG": "shop", "BUILDKITE_BRANCH": "main",
    "BUILDKITE_MESSAGE": "Add \"Meeza\" cards\\wallets\n\nA longer text", "BUILDKITE_BUILD_AUTHOR": "Sara", "BUILDKITE_LABEL": "Deploy",
    "BUILDKITE_BUILD_URL": "https://buildkite.com/nile/shop/builds/12", "BUILDKITE_JOB_ID": "job1", "ARABYBOT_KEY": "abk_test",
}


class ArabyBot(http.server.BaseHTTPRequestHandler):
    answers, got = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.got.append((self.path, self.headers["Authorization"], body))
        status, answer = self.answers.pop(0) if self.answers else (200, {"success": True})
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(answer).encode())

    def log_message(self, *_):
        pass


class Hook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ArabyBot)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        ArabyBot.answers, ArabyBot.got = [], []

    def hook(self, settings, path="", **build):
        env = {**BUILD, **build, "ARABYBOT_API": "http://127.0.0.1:%d/v1" % self.server.server_address[1], "PATH": path + os.environ["PATH"]}
        env.update({"BUILDKITE_PLUGIN_WHATSAPP_NOTIFY_" + name: value for name, value in settings.items()})
        done = subprocess.run([str(HOOK)], env={k: v for k, v in env.items() if v is not None}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        said = done.stdout.decode()
        self.assertEqual(done.returncode, 0, said)   # the step's own result is never changed
        self.assertNotIn("abk_test", said)
        return said

    def test_a_failure_with_a_template(self):
        said = self.hook({"TO": "+20 100 123 4567".replace(" ", ""), "TEMPLATE": "build_result", "LANGUAGE": "ar"})
        self.assertEqual(said, "WhatsApp: sent to 2010...567\n")
        path, key, body = ArabyBot.got[0]
        self.assertEqual((path, key), ("/v1/messages/template", "Bearer abk_test"))
        self.assertEqual(body, {
            "to": "201001234567", "reference": "buildkite-job1-201001234567", "template": "build_result", "language": "ar",
            "variables": ["[FAILED] nile/shop main", 'Deploy: Add "Meeza" cards\\wallets (Sara) https://buildkite.com/nile/shop/builds/12#job1']})

    def test_when_it_speaks(self):
        self.assertIn("nothing to say", self.hook({"TO": "201001234567"}, BUILDKITE_COMMAND_EXIT_STATUS="0"))
        self.assertIn("nothing to say", self.hook({"TO": "201001234567", "ON": "success"}))
        self.assertEqual(ArabyBot.got, [])
        for settings, build, title in (
            ({"ON": "always"}, {"BUILDKITE_COMMAND_EXIT_STATUS": "0"}, "[PASSED] nile/shop main"),
            ({"ON": "success"}, {"BUILDKITE_COMMAND_EXIT_STATUS": "0", "BUILDKITE_TAG": "v2"}, "[PASSED] nile/shop v2"),
            ({}, {"BUILDKITE_COMMAND_EXIT_STATUS": None}, "[FAILED] nile/shop main"),
            ({"ON": "always"}, {"BUILDKITE_JOB_CANCELLED": "true"}, "[CANCELLED] nile/shop main"),
        ):
            self.hook({"TO": "201001234567", **settings}, **build)
            self.assertTrue(ArabyBot.got[-1][2]["text"].startswith(title + "\n\nDeploy: "), ArabyBot.got[-1])
            self.assertEqual(ArabyBot.got[-1][0], "/v1/messages/text")

    def test_many_phones(self):
        said = self.hook({"TO_0": "00201001234567", "TO_1": "966501234567, 201001234567", "TO_2": "12", "FROM": "+201550000000"})
        self.assertEqual([body["to"] for _, _, body in ArabyBot.got], ["201001234567", "966501234567"])
        self.assertEqual(ArabyBot.got[0][2]["from"], "201550000000")
        self.assertIn("a number was left out", said)

    def test_a_long_arabic_message_keeps_its_link(self):
        self.hook({"TO": "201001234567", "TEMPLATE": "t"}, BUILDKITE_MESSAGE="تعديل " * 300)
        details = ArabyBot.got[0][2]["variables"][1]
        self.assertLessEqual(len(details), 600)
        self.assertTrue(details.endswith("… https://buildkite.com/nile/shop/builds/12#job1"))

    def test_a_busy_moment_is_tried_again(self):
        ArabyBot.answers = [(503, {})]
        self.assertIn("sent to", self.hook({"TO": "201001234567"}))
        self.assertEqual(ArabyBot.got[0], ArabyBot.got[1])

    def test_a_refusal_is_said_once(self):
        ArabyBot.answers = [(401, {"error_code": "INVALID_KEY", "message_en": "This key does not work."})]
        self.assertIn("2010...567 was not reached (401). This key does not work.", self.hook({"TO": "201001234567"}))
        self.assertEqual(len(ArabyBot.got), 1)

    def test_where_the_key_comes_from(self):
        self.assertIn("set ARABYBOT_KEY on the agent", self.hook({"TO": "201001234567"}, ARABYBOT_KEY=None))
        self.hook({"TO": "201001234567", "KEY_ENV": "TEAM_KEY"}, ARABYBOT_KEY=None, TEAM_KEY="abk_team")
        with tempfile.TemporaryDirectory() as folder:
            agent = pathlib.Path(folder, "buildkite-agent")
            agent.write_text('#!/usr/bin/env bash\n[[ "$*" == "secret get wa-key" ]] && echo abk_secret\n')
            agent.chmod(0o755)
            self.hook({"TO": "201001234567", "KEY_SECRET": "wa-key"}, path=folder + ":", ARABYBOT_KEY=None)
            self.assertIn("could not be read", self.hook({"TO": "201001234567", "KEY_SECRET": "other"}, path=folder + ":"))
        self.assertEqual([got[1] for got in ArabyBot.got], ["Bearer abk_team", "Bearer abk_secret"])


if __name__ == "__main__":
    unittest.main()
