#!/usr/bin/env python3
"""Offline tests for impact-based A20 validation gates."""

from __future__ import annotations

import pathlib
import sys
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "build"))

from importlib import import_module

verify_change = import_module("verify-change")


def gate_ids(plan: dict) -> set[str]:
    return {item["id"] for item in plan["gates"]}


def command_text(plan: dict) -> str:
    return "\n".join(item["command"] for item in plan["commands"])


class VerificationGateTests(unittest.TestCase):
    def test_docs_only_selects_docs_not_build(self) -> None:
        plan = verify_change.plan_for_paths(["docs/repository/README.md"])
        self.assertEqual(plan["status"], "ok")
        self.assertIn("docs", gate_ids(plan))
        self.assertFalse(plan["full_build_required"])
        self.assertNotIn("build-all.sh", command_text(plan))

    def test_gitignore_change_is_docs_only(self) -> None:
        plan = verify_change.plan_for_paths([".gitignore"])
        self.assertEqual(plan["status"], "ok")
        self.assertIn("docs", gate_ids(plan))
        self.assertFalse(plan["full_build_required"])
        self.assertNotIn("build-all.sh", command_text(plan))

    def test_flycast_change_only_builds_flycast_closure(self) -> None:
        plan = verify_change.plan_for_paths(["components/flycast/src/foo.cpp"])
        self.assertIn("component:flycast", gate_ids(plan))
        text = command_text(plan)
        self.assertIn("build/build-flycast.sh", text)
        self.assertIn("build/assemble-rootfs.sh", text)
        self.assertNotIn("build/build-all.sh", text)
        self.assertNotIn("build/build-ppsspp.sh", text)
        self.assertFalse(plan["full_build_required"])

    def test_platform_overlay_refreshes_rootfs_without_component_build(self) -> None:
        plan = verify_change.plan_for_paths(
            ["platform/wrappers/a20-retroarch"]
        )
        self.assertIn("runtime-platform", gate_ids(plan))
        text = command_text(plan)
        self.assertIn("A20_SKIP_PACKAGE_INSTALL=1", text)
        self.assertIn("tests/verify-rootfs-base.sh", text)
        self.assertNotIn("build/build-retroarch.sh", text)
        self.assertNotIn("build/build-all.sh", text)

    def test_package_list_rebuilds_base_rootfs_only_once(self) -> None:
        plan = verify_change.plan_for_paths(
            ["configs/rootfs/packages.list"]
        )
        self.assertEqual(gate_ids(plan), {"base-rootfs"})
        text = command_text(plan)
        self.assertIn("build/build-rootfs.sh", text)
        self.assertNotIn("build/rootfs-customize.sh", text)

    def test_unmodified_core_is_fetched_not_rebuilt(self) -> None:
        plan = verify_change.plan_for_paths(["components/fbneo"])
        self.assertIn("prebuilt-cores", gate_ids(plan))
        text = command_text(plan)
        self.assertIn("build/fetch-prebuilt-cores.sh", text)
        self.assertNotIn("build-fbneo", text)
        self.assertIn("not rebuilt", plan["gates"][0].get("note", ""))

    def test_kernel_change_selects_kernel_chain_and_hardware_gates(self) -> None:
        plan = verify_change.plan_for_paths(["configs/dts/meson-sm1-a20-min.dts"])
        self.assertIn("kernel", gate_ids(plan))
        text = command_text(plan)
        self.assertIn("build/build-linux.sh", text)
        self.assertIn("build/build-kernel-modules.sh", text)
        self.assertIn("dsi-only-reboot", plan["hardware_gates"])
        self.assertIn("no-hdmi-cold-boot", plan["hardware_gates"])
        self.assertNotIn("build/build-all.sh", text)

    def test_public_abi_lock_is_the_only_full_build_trigger(self) -> None:
        plan = verify_change.plan_for_paths(
            ["manifests/rootfs-packages.lock"]
        )
        self.assertFalse(plan["full_build_required"])
        self.assertIn("build/build-rootfs.sh", command_text(plan))
        self.assertNotIn("build/build-all.sh", command_text(plan))

        common = verify_change.plan_for_paths(["build/lib/common.sh"])
        self.assertTrue(common["full_build_required"])
        self.assertIn("build/build-all.sh", command_text(common))

    def test_unknown_path_fails_closed(self) -> None:
        plan = verify_change.plan_for_paths(["mystery/blob.dat"])
        self.assertEqual(plan["status"], "needs_classification")
        self.assertEqual(plan["unclassified"], ["mystery/blob.dat"])

    def test_multiple_components_merge_shared_assembly(self) -> None:
        plan = verify_change.plan_for_paths(
            ["components/cage/foo.c", "components/es-de/bar.cpp"]
        )
        ids = gate_ids(plan)
        self.assertIn("component:cage", ids)
        self.assertIn("component:es-de", ids)
        assemble = [
            item
            for item in plan["commands"]
            if "build/assemble-rootfs.sh" in item["command"]
        ]
        self.assertEqual(len(assemble), 1)

    def test_platform_readme_is_docs_only(self) -> None:
        plan = verify_change.plan_for_paths(
            ["platform/wrappers/README.md"]
        )
        self.assertIn("docs", gate_ids(plan))
        self.assertNotIn("runtime-platform", gate_ids(plan))
        self.assertFalse(plan["full_build_required"])

    def test_linux_manifest_selects_kernel_gate(self) -> None:
        plan = verify_change.plan_for_paths(
            ["manifests/components/linux.toml"]
        )
        self.assertIn("kernel", gate_ids(plan))
        self.assertIn("component-lock", gate_ids(plan))


if __name__ == "__main__":
    unittest.main()
