"""Unit tests for the GitHub multi-agent coordination CLI (scripts/agent_ops.py)."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("agent_ops", ROOT / "scripts" / "agent_ops.py")
assert SPEC is not None and SPEC.loader is not None
agent_ops = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(agent_ops)


class TestAgentOps(unittest.TestCase):
    def test_real_tasks_dag_is_valid_and_has_parallel_starters(self) -> None:
        doc = agent_ops.load_tasks_doc()
        errors = agent_ops.check_dag_integrity(doc)
        self.assertEqual(errors, [])

        by_id = {t["id"]: t for t in doc["tasks"]}
        ready = [t["id"] for t in doc["tasks"] if agent_ops.compute_effective_status(t, by_id) == "READY"]
        # T01, T03, T04, T06 should all be immediately runnable in parallel
        self.assertTrue({"T01", "T03", "T04", "T06"}.issubset(set(ready)))

    def test_detects_cycle_and_parallel_overlap(self) -> None:
        bad_doc = {
            "project": "test",
            "sprint": "s",
            "tasks": [
                {"id": "A", "title": "A", "role": "role:sim", "status": "open", "depends_on": ["B"], "owned_paths": ["x.py"], "acceptance": []},
                {"id": "B", "title": "B", "role": "role:eval", "status": "open", "depends_on": ["A"], "owned_paths": ["y.py"], "acceptance": []},
            ],
        }
        errs = agent_ops.check_dag_integrity(bad_doc)
        self.assertTrue(any("Cycle" in e for e in errs))

        overlap_doc = {
            "project": "test",
            "sprint": "s",
            "tasks": [
                {"id": "A", "title": "A", "role": "role:sim", "status": "open", "depends_on": [], "owned_paths": ["shared.py"], "acceptance": []},
                {"id": "B", "title": "B", "role": "role:eval", "status": "open", "depends_on": [], "owned_paths": ["shared.py"], "acceptance": []},
            ],
        }
        errs2 = agent_ops.check_dag_integrity(overlap_doc)
        self.assertTrue(any("overlapping" in e for e in errs2))

    def test_scope_checker_enforces_ownership_and_integrator_files(self) -> None:
        task = {
            "id": "T01",
            "role": "role:sim",
            "owned_paths": ["src/woc/sim/world.py", "tests/test_sim.py"],
        }
        self.assertEqual(
            agent_ops.check_changed_files_scope(
                task,
                ["src/woc/sim/world.py", "tests/test_sim.py", "handoffs/T01_sim.md"],
            ),
            [],
        )
        errs = agent_ops.check_changed_files_scope(
            task,
            ["SPEC.md", "src/woc/eval/metrics.py", "checkpoints/model.safetensors"],
        )
        self.assertEqual(len(errs), 4)  # SPEC integrator-only, metrics out-of-scope, checkpoints forbidden + out-of-scope

    def test_validate_handoff_file_checks_sections(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            # Missing handoff
            self.assertTrue(agent_ops.validate_handoff_file("T01", tmp_dir))

            # Incomplete handoff
            hf = tmp_dir / "T01_sim.md"
            hf.write_text("# Handoff: T01\n## 1. Summary of Changes\nDone\n", encoding="utf-8")
            errs = agent_ops.validate_handoff_file("T01", tmp_dir)
            self.assertEqual(len(errs), 3)

            # Complete handoff
            full = "\n".join(agent_ops.REQUIRED_HANDOFF_SECTIONS) + "\n"
            hf.write_text(full, encoding="utf-8")
            self.assertEqual(agent_ops.validate_handoff_file("T01", tmp_dir), [])


if __name__ == "__main__":
    unittest.main()
