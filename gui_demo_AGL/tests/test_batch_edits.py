"""Regression tests for step-scoped edit proposals, using an in-memory workflow."""
import copy
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from gui_demo_AGL import deepseek_editor, run_data, variants


class BatchEditsTest(unittest.TestCase):
    def setUp(self):
        plant = "TractorApp__plant_seeds"
        replant = "TractorApp__replant_seeds"
        self.workflow = {
            "step3": {"tool_name": plant, "tool_args": {"seed_spacing_cm": 5, "depth_cm": 4}},
            "step8": {"tool_name": replant, "tool_args": {"spacing_cm": 6, "depth_cm": 4.5},
                      "op_type": "TOOL_ERROR", "error_stage": "tool_call"},
        }
        self.plant = {"step_id": 3, "tool_name": plant, "changes": {"seed_spacing_cm": 7.5}}
        self.replant = {"step_id": 8, "tool_name": replant, "changes": {"spacing_cm": 8, "depth_cm": 3.5}}
        self.run = {"agent": run_data.normalize_workflow(self.workflow)}
        for name, value in (("get_run_record", {"sources": {"workflow": "fixture.json"}}),
                            ("_source_hashes", {}), ("_read", self.workflow)):
            mock = patch.object(variants, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def propose(self, selection, arguments):
        tool = SimpleNamespace(name="propose_workflow_edit", arguments=json.dumps(arguments))
        message = SimpleNamespace(tool_calls=[SimpleNamespace(function=tool)])
        answer = SimpleNamespace(choices=[SimpleNamespace(message=message)])
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "unused-by-mock"}), patch.object(deepseek_editor, "OpenAI") as api:
            client = api.return_value.__enter__.return_value
            client.chat.completions.create.return_value = answer
            return deepseek_editor.propose(self.run, selection, "Apply the requested spacing changes.")

    def test_batch_preview_uses_original_values_and_step_order(self):
        original = copy.deepcopy(self.workflow)
        edits = self.propose([8, 3], {"edits": [self.replant, self.plant]})
        self.assertEqual(edits, [self.plant, self.replant])
        preview = variants.validate_edits("run", list(reversed(edits)))
        self.assertEqual(preview, [
            {**self.plant, "before": {"seed_spacing_cm": 5}},
            {**self.replant, "before": {"spacing_cm": 6, "depth_cm": 4.5}},
        ])
        self.assertEqual(self.workflow, original)

    def test_model_must_cover_exact_selection_with_matching_tools_and_fields(self):
        cases = {
            "missing": [self.plant],
            "duplicate": [self.plant, self.plant],
            "outside selection": [self.plant, {**self.replant, "step_id": 12}],
            "wrong tool": [self.plant, {**self.replant, "tool_name": self.plant["tool_name"]}],
            "wrong spacing field": [self.plant, {**self.replant, "changes": {"seed_spacing_cm": 8}}],
        }
        for label, edits in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                self.propose([3, 8], {"edits": edits})
        with self.assertRaises(ValueError):
            self.propose([3, 3], {"edits": [self.plant]})

    def test_invalid_batch_is_rejected_before_accessing_version_storage(self):
        invalid = {**self.replant, "changes": {"depth_cm": 6}}
        for edits in ([self.plant, self.plant], [self.plant, invalid]):
            with self.subTest(edits=edits), patch.object(variants, "STORE", None), self.assertRaises(ValueError):
                variants.create_variant("run", edits=edits)

    def test_legacy_single_step_keeps_its_request_and_version_shape(self):
        edit = self.propose(3, self.plant)
        self.assertEqual(edit, self.plant)
        preview = variants.validate_edit("run", **edit)
        self.assertEqual(preview, variants.validate_edits("run", [edit])[0])
        old_status = {"id": "legacy-version", **preview}
        self.assertEqual(variants._with_edits(old_status.copy()), {**old_status, "edits": [preview]})


if __name__ == "__main__":
    unittest.main()
