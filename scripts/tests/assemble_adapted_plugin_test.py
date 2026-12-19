import json
import unittest

from adapted_plugin_fixture import AssembleTestCase, make_claude_code_tree


class AssembleCodexTest(AssembleTestCase):
    def test_points_skills_at_the_codex_adapter_and_writes_a_local_marketplace(self):
        # Arrange
        tree = make_claude_code_tree(self.work)

        # Act
        result = self.assemble("codex", tree)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.out))
        swarm = self.skill_text("pstack", "skills", "swarm", "SKILL.md")
        self.assertIn(
            "In Codex, read [the Codex adapter](../../docs/harness/codex.md) "
            "once per session before you follow this skill. It maps the Cursor "
            "names in pstack skills to Codex.",
            swarm,
        )
        self.assertNotIn("claude-code.md", swarm)
        self.assertEqual(
            self.skill_text("pstack", "docs", "harness", "codex.md"),
            "# pstack in this agent\n",
        )
        manifest = json.loads(self.skill_text("pstack", ".codex-plugin", "plugin.json"))
        self.assertEqual(
            (manifest["name"], manifest["version"], manifest["skills"]),
            ("pstack", "1.2.3", "./skills/"),
        )
        marketplace = json.loads(
            self.skill_text(".agents", "plugins", "marketplace.json")
        )
        self.assertEqual(marketplace["name"], "agents-dotfiles-adapted")
        self.assertEqual(
            marketplace["plugins"][0]["source"], {"source": "local", "path": "./pstack"}
        )

    def test_leaves_out_the_claude_code_adapter_and_claude_subagents(self):
        tree = make_claude_code_tree(self.work)

        self.assemble("codex", tree)

        self.assertFalse(
            (self.out / "pstack" / "docs" / "harness" / "claude-code.md").exists()
        )
        self.assertFalse((self.out / "pstack" / "agents").exists())
        self.assertTrue(
            (self.out / "pstack" / "docs" / "guide" / "01-setup.md").exists()
        )


class AssembleAntigravityTest(AssembleTestCase):
    def test_writes_a_plugin_manifest_at_the_plugin_root(self):
        tree = make_claude_code_tree(self.work)

        result = self.assemble("agy", tree)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.out / "pstack"))
        manifest = json.loads(self.skill_text("pstack", "plugin.json"))
        self.assertEqual((manifest["name"], manifest["version"]), ("pstack", "1.2.3"))
        self.assertIn(
            "[the Antigravity adapter](../../docs/harness/agy.md)",
            self.skill_text("pstack", "skills", "swarm", "SKILL.md"),
        )

    def test_drops_the_user_only_flag_antigravity_also_hides_from_slash_commands(
        self,
    ):
        tree = make_claude_code_tree(self.work)

        self.assemble("agy", tree)

        self.assertNotIn(
            "disable-model-invocation",
            self.skill_text("pstack", "skills", "correct", "SKILL.md"),
        )

    def test_codex_keeps_the_user_only_flag(self):
        tree = make_claude_code_tree(self.work)

        self.assemble("codex", tree)

        self.assertIn(
            "disable-model-invocation: true",
            self.skill_text("pstack", "skills", "correct", "SKILL.md"),
        )


class AssembleOpenCodeTest(AssembleTestCase):
    def test_rewrites_links_for_skills_installed_beside_a_pstack_folder(self):
        tree = make_claude_code_tree(self.work)

        self.assemble("opencode", tree)

        swarm = self.skill_text("skills", "swarm", "SKILL.md")
        self.assertIn(
            "[the OpenCode adapter](../../pstack/docs/harness/opencode.md)", swarm
        )
        self.assertIn("[setup](../../pstack/docs/guide/01-setup.md)", swarm)
        self.assertTrue(
            (self.out / "pstack" / "docs" / "harness" / "opencode.md").exists()
        )


class AssembleFailureTest(AssembleTestCase):
    def test_fails_when_no_skill_carries_the_upstream_adapter_sentence(self):
        tree = make_claude_code_tree(self.work, with_adapter_sentence=False)

        result = self.assemble("codex", tree)

        self.assertEqual(result.returncode, 1)
        self.assertIn("adapter sentence", result.stderr)

    def test_rejects_an_unknown_harness(self):
        tree = make_claude_code_tree(self.work)

        result = self.assemble("cursor", tree)

        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
