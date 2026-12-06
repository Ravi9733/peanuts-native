"""Tests for the AutoPort input inspector (no game dump or external tools needed)."""
import importlib.util
import json
import tempfile
import unittest
import subprocess
from unittest import mock
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport.py"
DIAG_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport_diagnose.py"
SPEC = importlib.util.spec_from_file_location("autoport", SCRIPT)
autoport = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(autoport)
DIAG_SPEC = importlib.util.spec_from_file_location("autoport_diagnose", DIAG_SCRIPT)
autoport_diagnose = importlib.util.module_from_spec(DIAG_SPEC)
DIAG_SPEC.loader.exec_module(autoport_diagnose)
REPAIR_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport_repair.py"
REPAIR_SPEC = importlib.util.spec_from_file_location("autoport_repair", REPAIR_SCRIPT)
autoport_repair = importlib.util.module_from_spec(REPAIR_SPEC)
REPAIR_SPEC.loader.exec_module(autoport_repair)
COMPAT_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport_compat.py"
COMPAT_SPEC = importlib.util.spec_from_file_location("autoport_compat", COMPAT_SCRIPT)
autoport_compat = importlib.util.module_from_spec(COMPAT_SPEC)
COMPAT_SPEC.loader.exec_module(autoport_compat)
VALIDATE_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport_validate.py"
VALIDATE_SPEC = importlib.util.spec_from_file_location("autoport_validate", VALIDATE_SCRIPT)
autoport_validate = importlib.util.module_from_spec(VALIDATE_SPEC)
VALIDATE_SPEC.loader.exec_module(autoport_validate)
PROFILE_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport_profiles.py"
PROFILE_SPEC = importlib.util.spec_from_file_location("autoport_profiles", PROFILE_SCRIPT)
autoport_profiles = importlib.util.module_from_spec(PROFILE_SPEC)
PROFILE_SPEC.loader.exec_module(autoport_profiles)
AI_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "autoport_ai.py"
AI_SPEC = importlib.util.spec_from_file_location("autoport_ai", AI_SCRIPT)
autoport_ai = importlib.util.module_from_spec(AI_SPEC)
AI_SPEC.loader.exec_module(autoport_ai)


class AutoPortInputTests(unittest.TestCase):
    def test_default_pack_path_matches_android_packer_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp) / "game"
            game.mkdir()
            expected = Path(tmp) / "0100DBF01000A000-work" / "android-pack"
            self.assertEqual(autoport.default_pack_path(game, "0100DBF01000A000"), expected)

    def test_identity_only_placeholder_is_not_build_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "01009E701356A000"
            profile.mkdir()
            (profile / "game.tsv").write_text(
                "# Provisional identity-only profile\ntitle_id\t01009E701356A000\n",
                encoding="utf-8",
            )
            self.assertEqual(autoport.inspect_profile(profile)["state"], "identity_only")

    def test_generated_profile_requires_build_and_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "01009E701356A000"
            profile.mkdir()
            (profile / "game.tsv").write_text(
                "title_id\t01009E701356A000\nprogram_id\t01009E701356A000\n",
                encoding="utf-8",
            )
            info = autoport.inspect_profile(profile)
            self.assertEqual(info["state"], "incomplete")
            self.assertEqual(info["missing_keys"], ["build", "modules"])

    def test_generated_profile_replaces_only_identity_placeholder_and_keeps_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "01009E701356A000"
            profile.mkdir()
            (profile / "game.tsv").write_text(
                "# Provisional identity-only profile\ntitle_id\t01009E701356A000\n",
                encoding="utf-8",
            )
            candidate = root / "candidate"
            candidate.mkdir()
            (candidate / "game.tsv").write_text(
                "title_id\t01009E701356A000\nprogram_id\t01009E701356A000\n"
                "build\t1.0\t1.0\tmain=abc\nmodules\tmain\n",
                encoding="utf-8",
            )
            backup = autoport.install_generated_profile(
                candidate, profile, "identity_only", root / "work"
            )
            self.assertEqual(autoport.inspect_profile(profile)["state"], "ready")
            self.assertTrue(Path(backup).is_dir())
            self.assertIn("Provisional identity-only profile", (Path(backup) / "game.tsv").read_text())

    def test_generated_profile_never_overwrites_hand_maintained_incomplete_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = root / "01009E701356A000"
            profile.mkdir()
            (profile / "game.tsv").write_text("title_id\t01009E701356A000\n", encoding="utf-8")
            candidate = root / "candidate"
            candidate.mkdir()
            (candidate / "game.tsv").write_text(
                "title_id\t01009E701356A000\nprogram_id\t01009E701356A000\n"
                "build\t1.0\t1.0\tmain=abc\nmodules\tmain\n",
                encoding="utf-8",
            )
            with self.assertRaises(RuntimeError):
                autoport.install_generated_profile(
                    candidate, profile, "incomplete", root / "work"
                )
            self.assertEqual((profile / "game.tsv").read_text(), "title_id\t01009E701356A000\n")

    def test_title_id_is_inferred_from_dump_folder(self):
        self.assertEqual(
            autoport.title_id_from_path(Path("/games/Test [0100DBF01000A000]")),
            "0100DBF01000A000",
        )

    def test_direct_layout_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "exefs").mkdir()
            (root / "romfs").mkdir()
            layout, exefs, romfs = autoport.dump_layout(root)
            self.assertEqual(layout, "direct-layout")
            self.assertEqual(exefs, root / "exefs")
            self.assertEqual(romfs, root / "romfs")

    def test_base_layout_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base" / "exefs").mkdir(parents=True)
            (root / "base" / "romfs").mkdir()
            self.assertEqual(autoport.dump_layout(root)[0], "base-layout")

    def test_inspection_includes_local_compatibility_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp) / "game-0100DBF01000A000"
            (game / "exefs").mkdir(parents=True)
            (game / "romfs").mkdir()
            (game / "exefs" / "main").write_bytes(b"test main")
            report, _, _ = autoport.inspect_game(game, None)
            self.assertIn("compatibility", report)
            self.assertEqual(report["compatibility"]["match"], "none")

    def test_inspection_includes_profile_suggestion_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = Path(tmp) / "game-0100DBF01000A000"
            (game / "exefs").mkdir(parents=True)
            (game / "romfs").mkdir()
            (game / "exefs" / "main").write_bytes(b"test main")
            report, _, _ = autoport.inspect_game(game, None)
            self.assertIn("profile_suggestions", report)
            self.assertFalse(report["profile_suggestions"]["automatic_copy_performed"])

    def test_unknown_layout_is_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(autoport.dump_layout(Path(tmp)), ("unknown", None, None))

    def test_direct_layout_staging_uses_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game = root / "game"
            (game / "exefs").mkdir(parents=True)
            (game / "romfs").mkdir()
            work = root / "work"
            staged = autoport.prepare_survey_input(
                game, "direct-layout", game / "exefs", game / "romfs", work
            )
            self.assertTrue((staged / "base" / "exefs").is_symlink())
            self.assertTrue((staged / "base" / "romfs").is_symlink())
            self.assertEqual((staged / "base" / "exefs").resolve(), (game / "exefs").resolve())

    def test_diagnosis_classifies_memory_overflow(self):
        report = autoport_diagnose.diagnose(
            "SetHeapSize requested 0xc9400000 > app pool 0xcd500000",
            stage="android_pack",
        )
        self.assertEqual(report["classification"], "memory_pool_overflow")
        self.assertFalse(report["automatic_edit_performed"])

    def test_unknown_failure_is_not_guessed(self):
        report = autoport_diagnose.diagnose("some unrelated message")
        self.assertEqual(report["classification"], "unclassified")
        self.assertEqual(report["matches"], [])


class AutoPortRepairGuardTests(unittest.TestCase):
    def test_allows_python_source_patch(self):
        patch = """diff --git a/scripts/example.py b/scripts/example.py
index 1111111..2222222 100644
--- a/scripts/example.py
+++ b/scripts/example.py
@@ -1 +1 @@
-print('old')
+print('new')
"""
        result = autoport_repair.inspect_patch(patch)
        self.assertEqual(result["files"], ["scripts/example.py"])
        self.assertEqual(result["changed_lines"], 2)

    def test_rejects_path_traversal(self):
        with self.assertRaises(autoport_repair.PatchRejected):
            autoport_repair.inspect_patch(
                "diff --git a/scripts/../secret.py b/scripts/../secret.py\n"
            )

    def test_rejects_game_data_and_shader_paths(self):
        for path in ("dm/games/0100000000000000/game.tsv", "dm/shaders/cache.py"):
            with self.subTest(path=path):
                patch = f"diff --git a/{path} b/{path}\n"
                with self.assertRaises(autoport_repair.PatchRejected):
                    autoport_repair.inspect_patch(patch)

    def test_rejects_binary_and_file_deletion(self):
        with self.assertRaises(autoport_repair.PatchRejected):
            autoport_repair.inspect_patch("GIT binary patch\n")
        with self.assertRaises(autoport_repair.PatchRejected):
            autoport_repair.inspect_patch(
                "diff --git a/scripts/x.py b/scripts/x.py\n"
                "deleted file mode 100644\n"
            )

    def test_rejects_mismatched_diff_header_and_file_header(self):
        patch = """diff --git a/scripts/safe.py b/scripts/safe.py
index 1111111..2222222 100644
--- a/scripts/safe.py
+++ b/scripts/other.py
@@ -1 +1 @@
-old
+new
"""
        with self.assertRaises(autoport_repair.PatchRejected):
            autoport_repair.inspect_patch(patch)

    def test_rejects_non_python_files(self):
        with self.assertRaises(autoport_repair.PatchRejected):
            autoport_repair.inspect_patch(
                "diff --git a/scripts/config.json b/scripts/config.json\n"
            )


class AutoPortCompatibilityTests(unittest.TestCase):
    def test_fingerprint_hashes_only_known_executable_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main").write_bytes(b"main-binary")
            (root / "sdk").write_bytes(b"sdk-binary")
            (root / "romfs-file").write_bytes(b"ignored")
            fp = autoport_compat.fingerprint(root, "0100DBF01000A000")
            self.assertEqual(fp["module_set"], ["main", "sdk"])
            self.assertEqual(len(fp["modules"]["main"]), 64)
            self.assertNotIn("romfs-file", fp["modules"])

    def test_exact_build_match_is_distinct_from_title_only_match(self):
        modules = {"main": "a" * 64}
        db = {"schema": 1, "records": [
            {"title_id": "0100DBF01000A000", "modules": modules, "validation": "static"}
        ]}
        exact = autoport_compat.match_fingerprint(
            {"title_id": "0100DBF01000A000", "modules": modules}, db
        )
        self.assertEqual(exact["match"], "exact")
        different = autoport_compat.match_fingerprint(
            {"title_id": "0100DBF01000A000", "modules": {"main": "b" * 64}}, db
        )
        self.assertEqual(different["match"], "same_title_different_build")
        self.assertEqual(different["confidence"], "low")

    def test_compatibility_record_requires_validated_level_and_hash(self):
        with self.assertRaises(ValueError):
            autoport_compat.validate_record({
                "title_id": "0100DBF01000A000", "modules": {"main": "not-a-hash"},
                "validation": "gameplay"
            })

class AutoPortPackValidationTests(unittest.TestCase):
    def test_pack_manifest_missing_artifacts_is_not_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pack.tsv").write_text(
                "title_id\t0100DBF01000A000\n"
                "target\tandroid\nmodules\tmain\nromfs\tromfs\n",
                encoding="utf-8"
            )
            result = autoport_validate.validate_pack(root)
            self.assertFalse(result["static_valid"])
            self.assertIn("main.patched.bin", result["missing_artifacts"])
            self.assertFalse(result["device_launch_tested"])

    def test_pack_manifest_accepts_required_static_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.patched.bin").write_bytes(b"code")
            (root / "main.android.key").write_bytes(b"key")
            (root / "pack.tsv").write_text(
                "title_id\t0100DBF01000A000\n"
                "target\tandroid\nmodules\tmain\nromfs\tbase/romfs\n",
                encoding="utf-8"
            )
            result = autoport_validate.validate_pack(root)
            self.assertTrue(result["static_valid"])
            self.assertEqual(result["missing_artifacts"], [])

    def test_pack_manifest_validates_shader_library_header_and_stamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.patched.bin").write_bytes(b"code")
            (root / "main.android.key").write_text("rewrite-key", encoding="utf-8")
            shader_dir = root / "shaders" / "v-abcdef012345"
            shader_dir.mkdir(parents=True)
            title_id = "0100DBF01000A000"
            inputs = "0123456789ab"
            (shader_dir / "dmsh_vk.lib").write_bytes(b"verified shader library fixture")
            (shader_dir / "inputs.tsv").write_text(
                "# stamp\ngame\t" + title_id + "\ninputs\t" + inputs + "\n",
                encoding="utf-8"
            )
            (root / "pack.tsv").write_text(
                "title_id\t" + title_id + "\ntarget\tandroid\nmodules\tmain\n"
                "romfs\tbase/romfs\nshaders\tshaders/v-abcdef012345/dmsh_vk.lib\n",
                encoding="utf-8"
            )
            result = autoport_validate.validate_pack(root)
            self.assertTrue(result["static_valid"])
            self.assertEqual(result["shader_library"]["inputs_stamp"], inputs)

    def test_pack_manifest_rejects_shader_library_from_other_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.patched.bin").write_bytes(b"code")
            (root / "main.android.key").write_text("rewrite-key", encoding="utf-8")
            shader_dir = root / "shaders" / "v-abcdef012345"
            shader_dir.mkdir(parents=True)
            (shader_dir / "dmsh_vk.lib").write_bytes(b"shader library fixture")
            (shader_dir / "inputs.tsv").write_text(
                "game\t0100123400000000\ninputs\t0123456789ab\n",
                encoding="utf-8"
            )
            (root / "pack.tsv").write_text(
                "title_id\t0100DBF01000A000\ntarget\tandroid\nmodules\tmain\n"
                "shaders\tshaders/v-abcdef012345/dmsh_vk.lib\n",
                encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                autoport_validate.validate_pack(root)

    def test_pack_manifest_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pack.tsv").write_text(
                "title_id\t0100DBF01000A000\ntarget\tandroid\n"
                "modules\tmain\nromfs\t../outside\n",
                encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                autoport_validate.validate_pack(root)


class AutoPortProfileSuggestionTests(unittest.TestCase):
    def test_exact_fingerprint_suggests_only_hash_verified_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exefs = root / "exefs"
            exefs.mkdir()
            (exefs / "main").write_bytes(b"same executable")
            title_id = "0100DBF01000A000"
            profile = root / "dm" / "games" / title_id / "game.tsv"
            profile.parent.mkdir(parents=True)
            profile.write_text("title_id\t" + title_id + "\n", encoding="utf-8")
            fingerprint = autoport_compat.fingerprint(exefs, title_id)
            record = {
                "title_id": title_id,
                "modules": fingerprint["modules"],
                "validation": "device_smoke",
                "profile_path": f"dm/games/{title_id}/game.tsv",
                "profile_sha256": autoport_profiles.file_sha256(profile),
            }
            db = root / "db.json"
            db.write_text(__import__("json").dumps({"schema": 1, "records": [record]}), encoding="utf-8")
            result = autoport_profiles.suggest(exefs, title_id, db, root)
            self.assertEqual(len(result["suggestions"]), 1)
            self.assertTrue(result["suggestions"][0]["reuse_allowed"])
            self.assertFalse(result["automatic_copy_performed"])

    def test_profile_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            title_id = "0100DBF01000A000"
            profile = root / "dm" / "games" / title_id / "game.tsv"
            profile.parent.mkdir(parents=True)
            profile.write_text("changed\n", encoding="utf-8")
            record = {
                "title_id": title_id,
                "profile_path": f"dm/games/{title_id}/game.tsv",
                "profile_sha256": "0" * 64,
            }
            _, reason = autoport_profiles.resolve_profile(root, record)
            self.assertIn("hash mismatch", reason)

    def test_cross_title_match_never_suggests_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exefs = root / "exefs"
            exefs.mkdir()
            (exefs / "main").write_bytes(b"shared")
            current_id = "0100DBF01000A000"
            other_id = "0100123400000000"
            modules = autoport_compat.fingerprint(exefs, current_id)["modules"]
            record = {"title_id": other_id, "modules": modules, "validation": "gameplay"}
            db = root / "db.json"
            db.write_text(__import__("json").dumps({"schema": 1, "records": [record]}), encoding="utf-8")
            result = autoport_profiles.suggest(exefs, current_id, db, root)
            self.assertEqual(result["suggestions"], [])
            self.assertEqual(result["fingerprint_match"], "same_main_hash_other_title")


class AutoPortAIPlannerTests(unittest.TestCase):
    def test_secret_values_are_redacted_before_prompt_creation(self):
        safe = autoport_ai.sanitize("Authorization: Bearer abcdefghijklmnop\napi_key=ghp_abcdefghijklmnopqrstuvwxyz")
        self.assertNotIn("abcdefghijklmnop", safe)
        self.assertNotIn("ghp_abcdefghijklmnopqrstuvwxyz", safe)
        self.assertIn("<REDACTED>", safe)

    def test_prepare_request_includes_diagnosis_and_bounded_source_context(self):
        report = autoport_ai.prepare_request(
            "VK_ERROR_DEVICE_LOST while submitting command buffer",
            stage="android_runtime",
            root=Path(__file__).resolve().parents[3],
        )
        self.assertEqual(report["diagnosis"]["classification"], "vulkan_device_lost")
        self.assertFalse(report["provider_call_performed"])
        self.assertLessEqual(len(report["log_excerpt"]), autoport_ai.MAX_LOG_CHARS)
        self.assertTrue(all(item["path"].endswith(".py") for item in report["source_context"]))

    def test_response_accepts_guarded_python_diff(self):
        patch = (
            "diff --git a/scripts/autoport.py b/scripts/autoport.py\n"
            "--- a/scripts/autoport.py\n"
            "+++ b/scripts/autoport.py\n"
            "@@ -1,1 +1,1 @@\n"
            "-import argparse\n"
            "+import argparse  # validated proposal\n"
        )
        response = {
            "schema": 1, "classification": "vulkan_device_lost",
            "summary": "Small source-only test patch.", "patch": patch,
        }
        result = autoport_ai.validate_response(response, "vulkan_device_lost")
        self.assertTrue(result["accepted"])
        self.assertTrue(result["patch_present"])
        self.assertEqual(result["patch_validation"]["files"], ["scripts/autoport.py"])

    def test_response_rejects_game_data_patch(self):
        patch = (
            "diff --git a/dm/games/0100DBF01000A000/game.tsv b/dm/games/0100DBF01000A000/game.tsv\n"
            "--- a/dm/games/0100DBF01000A000/game.tsv\n"
            "+++ b/dm/games/0100DBF01000A000/game.tsv\n"
            "@@ -1 +1 @@\n-old\n+new\n"
        )
        response = {
            "schema": 1, "classification": "vulkan_device_lost",
            "summary": "unsafe", "patch": patch,
        }
        with self.assertRaises(ValueError):
            autoport_ai.validate_response(response, "vulkan_device_lost")


    def test_apply_response_uses_new_worktree_and_keeps_source_checkout_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.name", "AutoPort Test"], check=True)
            (root / "scripts").mkdir()
            (root / "scripts" / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
            tests_dir = root / "dm" / "tools" / "tests"
            tests_dir.mkdir(parents=True)
            (tests_dir / "test_autoport.py").write_text(
                "import unittest\nclass Smoke(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n",
                encoding="utf-8"
            )
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-m", "fixture"], check=True, capture_output=True)
            patch = (
                "diff --git a/scripts/sample.py b/scripts/sample.py\n"
                "--- a/scripts/sample.py\n+++ b/scripts/sample.py\n"
                "@@ -1 +1 @@\n-VALUE = 1\n+VALUE = 2\n"
            )
            response = {
                "schema": 1, "classification": "compiler_failure",
                "summary": "Update the fixture value.", "patch": patch,
            }
            result = autoport_ai.apply_response_in_worktree(
                response, "compiler_failure", root, Path(tmp) / "worktrees"
            )
            self.assertTrue(result["applied"])
            self.assertTrue(result["source_checkout_unchanged"])
            self.assertEqual((root / "scripts" / "sample.py").read_text(), "VALUE = 1\n")
            self.assertTrue((Path(result["worktree"]) / "scripts" / "sample.py").read_text().startswith("VALUE = 2"))
            subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", result["worktree"]], check=True)


    def test_responses_api_output_text_extraction(self):
        payload = {"output": [{"type": "message", "content": [
            {"type": "output_text", "text": '{"schema":1}'}
        ]}]}
        self.assertEqual(autoport_ai.extract_responses_text(payload), '{"schema":1}')

    def test_provider_requires_key_before_network(self):
        artifact = {"schema": 1, "provider_call_performed": False}
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                autoport_ai.call_openai_responses(artifact, api_key="")



    def test_explicit_rebuild_runs_only_in_repair_worktree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worktree = root / "repair"
            scripts = worktree / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "autoport.py").write_text(
                "import sys\nprint('AUTO_PORT_REBUILD', *sys.argv[1:])\n",
                encoding="utf-8",
            )
            game = root / "game"
            game.mkdir()
            result = autoport_ai.rebuild_in_worktree(worktree, game, jobs=2, no_shaders=True)
            self.assertEqual(result["exit_code"], 0)
            self.assertTrue(result["static_validation_requested"])
            self.assertIn("--no-shaders", result["command"])
            self.assertIn("AUTO_PORT_REBUILD", Path(result["log"]).read_text())

    def test_provider_requires_explicit_model_configuration(self):
        artifact = {"schema": 1, "provider_call_performed": False}
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": "test-secret"}, clear=True):
            with self.assertRaisesRegex(ValueError, "AUTOPORT_AI_MODEL"):
                autoport_ai.call_openai_responses(artifact)

    def test_provider_output_text_joins_multiple_blocks_with_newlines(self):
        payload = {"output": [{"type": "message", "content": [
            {"type": "output_text", "text": '{"schema":1,'},
            {"type": "output_text", "text": '"patch":""}'}
        ]}]}
        self.assertEqual(autoport_ai.extract_responses_text(payload), '{"schema":1,\n"patch":""}')

    def test_provider_request_uses_responses_endpoint_and_no_storage(self):
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size=-1):
                return json.dumps({"output": [{"type": "message", "content": [
                    {"type": "output_text", "text": '{"schema":1,"classification":"unclassified","summary":"no fix","patch":""}'}
                ]}]}).encode()
        artifact = {
            "schema": 1, "provider_call_performed": False,
            "planner_contract": "JSON only", "diagnosis": {"classification": "unclassified"},
        }
        with mock.patch.object(autoport_ai.urllib.request, "urlopen", return_value=FakeResponse()) as opened:
            result = autoport_ai.call_openai_responses(artifact, api_key="test-secret", model="test-model")
        self.assertIn('"schema":1', result)
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        body = json.loads(request.data.decode())
        self.assertFalse(body["store"])
        self.assertEqual(body["model"], "test-model")

    def test_response_rejects_wrong_diagnosis_classification(self):
        response = {
            "schema": 1, "classification": "process_oom",
            "summary": "wrong category", "patch": "",
        }
        with self.assertRaises(ValueError):
            autoport_ai.validate_response(response, "vulkan_device_lost")



class AutoPortAndroidUiContractTests(unittest.TestCase):
    """Keep the launcher entry point and its privacy/safety boundaries wired."""

    def test_help_page_opens_autoport_assistant(self):
        root = Path(__file__).resolve().parents[3]
        main = (root / "android/app/src/main/java/dev/nxnative/android/MainActivity.java").read_text(encoding="utf-8")
        manifest = (root / "android/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
        self.assertIn('"AutoPort assistant"', main)
        self.assertIn('new Intent(this, AutoPortActivity.class)', main)
        self.assertIn('android:name=".AutoPortActivity"', manifest)
        self.assertIn('android:process=":autoport"', manifest)

    def test_ui_keeps_log_local_until_explicit_ai_consent(self):
        root = Path(__file__).resolve().parents[3]
        source = (root / "android/app/src/main/java/dev/nxnative/android/AutoPortActivity.java").read_text(encoding="utf-8")
        self.assertIn('24L * 1024 * 1024', source)
        self.assertIn('"scripts/autoport_diagnose.py"', source)
        self.assertIn('"--consent-send"', source)
        self.assertIn('setenv("OPENAI_API_KEY", "")', source)
        self.assertIn('setenv("AUTOPORT_AI_MODEL", "")', source)
        self.assertIn('Review sanitized AI request', source)
        self.assertIn('setPositiveButton("Send to OpenAI"', source)
        self.assertLess(source.index('showRequestReview(request, safePreview)'), source.index('"--consent-send"'))
        self.assertIn('No patch was applied and no game was rebuilt.', source)
        self.assertNotIn('"repair-once"', source)



if __name__ == "__main__":
    unittest.main()
