"""Prompt contracts, version changes and startup validation without API calls."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.core.prompt_loader import PROMPT_ROOT, PromptConfigError, load_prompts


class PromptTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        shutil.copytree(PROMPT_ROOT / "v1", self.root / "v1")
        load_prompts.cache_clear()
        self.addCleanup(load_prompts.cache_clear)

    def test_load_from_unrelated_directory_and_cache_without_user_data(self):
        with chdir(self.root), self.assertLogs("src.core.prompt_loader", level="INFO") as logs:
            prompts = load_prompts("v1")
        self.assertEqual(set(prompts), {"system", "transfer", "check_ooo", "check_loans", "set_ooo"})
        with patch.object(Path, "read_text", side_effect=AssertionError("unexpected reread")):
            self.assertIs(load_prompts("v1"), prompts)
        with self.assertRaises(TypeError):
            prompts["system"] = "modified"
        with self.assertRaises(KeyError):
            _ = prompts["../settings"]
        self.assertIn("v1", logs.output[0])
        self.assertNotIn("helpful assistant", logs.output[0])

    def test_examples_are_json_and_input_is_interpolated_once(self):
        prompts = load_prompts("v1")
        question = '東京 {input_str} {reference} {"name": "example"}'
        examples = {
            "transfer": {"fromUsername": "user1", "toUsername": "user2"},
            "check_ooo": {"username": "user1"},
            "check_loans": {"username": "user1"},
            "set_ooo": {"username": "user1", "oooStatus": True},
        }
        for name, example in examples.items():
            with self.subTest(name=name):
                rendered = prompts[name].format(input_str=question)
                self.assertIn("Input: " + question, rendered)
                self.assertEqual(json.loads(rendered.split("Example: ")[1]), example)
                self.assertNotIn(question, prompts[name])
                with self.assertRaises(KeyError):
                    prompts[name].format()

    def test_invalid_versions_never_read_files(self):
        for version in ("", "latest", "v0", "V1", "v01", "../v1", "v1\\system", "v1.0"):
            with self.subTest(version=version), patch.object(Path, "read_text") as read:
                with self.assertRaises(PromptConfigError):
                    load_prompts(version, self.root)
                read.assert_not_called()

    def test_all_files_validated_before_use(self):
        file = self.root / "v1" / "set_ooo.txt"
        file.unlink()
        with self.assertRaisesRegex(PromptConfigError, "v1/set_ooo"):
            load_prompts("v1", self.root)
        file.write_bytes(b"\xff")
        with self.assertRaisesRegex(PromptConfigError, "UTF-8"):
            load_prompts("v1", self.root)

    def test_rejects_missing_extra_unsafe_or_malformed_fields(self):
        invalid = ("", "{unknown}", "{reference}{extra}", "{reference}{reference}",
                   "{reference.__class__}", "{reference[0]}", "{reference!r}",
                   "{reference:>20}", "{reference", "{{reference}}")
        for template in invalid:
            with self.subTest(template=template):
                (self.root / "v1" / "system.txt").write_text("private " + template, encoding="utf-8")
                with self.assertRaisesRegex(PromptConfigError, "v1/system") as error:
                    load_prompts("v1", self.root)
                self.assertNotIn("private", str(error.exception))

    def test_version_selection_and_rollback(self):
        shutil.copytree(self.root / "v1", self.root / "v2")
        (self.root / "v2" / "system.txt").write_text("Version two {reference}", encoding="utf-8")

        def render(version):
            return load_prompts(version, self.root)["system"].format(reference="example")

        original = render("v1")
        self.assertIn("Never assume confirmation", original)
        self.assertEqual(render("v2"), "Version two example")
        self.assertEqual(render("v1"), original)

    def test_missing_configured_version_prevents_service_startup(self):
        env = dict(os.environ, LLM_PROVIDER="mistral", MISTRAL_API_KEY="offline-test",
                   PYTHON_DOTENV_DISABLED="1", PROMPT_VERSION="v999999")
        result = subprocess.run(
            [sys.executable, "-c", "import src.main"], cwd=PROMPT_ROOT.parents[1],
            env=env, capture_output=True, text=True, timeout=45,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PromptConfigError", result.stderr)
        self.assertIn("v999999/system", result.stderr)
        self.assertNotIn("offline-test", result.stderr)
