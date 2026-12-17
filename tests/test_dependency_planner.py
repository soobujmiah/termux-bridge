import unittest
from unittest.mock import patch

from termux_bridge.dependency_planner import (
    PackageManagerEvidence,
    build_dependency_plan,
    detect_native_package_manager,
)


class DependencyPlannerTests(unittest.TestCase):
    def test_native_pkg_detection_requires_termux_prefix_and_exact_binary(self):
        prefix = "/data/data/com.termux/files/usr"
        binary = prefix + "/bin/pkg"
        evidence = detect_native_package_manager(
            {"PREFIX": prefix, "TERMUX_VERSION": "0.119"},
            which=lambda name: binary if name == "pkg" else None,
        )
        self.assertIsNotNone(evidence)
        self.assertEqual(evidence.manager, "termux-pkg")
        self.assertEqual(evidence.environment, "native")

    def test_detection_rejects_non_termux_pkg_on_path(self):
        evidence = detect_native_package_manager(
            {"PREFIX": "/usr/local"},
            which=lambda name: "/usr/bin/pkg",
        )
        self.assertIsNone(evidence)

    def test_detection_rejects_path_shadowing(self):
        prefix = "/data/data/com.termux/files/usr"
        evidence = detect_native_package_manager(
            {"PREFIX": prefix, "TERMUX_VERSION": "0.119"},
            which=lambda name: "/tmp/untrusted/pkg",
        )
        self.assertIsNone(evidence)

    def test_plan_is_deterministic_and_deduplicates_packages(self):
        evidence = PackageManagerEvidence(
            "termux-pkg", "/data/data/com.termux/files/usr/bin/pkg",
            "native", "test",
        )
        first = build_dependency_plan(["git", "python", "git"], environment="native", evidence=evidence)
        second = build_dependency_plan(["git", "python"], environment="native", evidence=evidence)
        self.assertEqual(first.plan_digest, second.plan_digest)
        self.assertEqual(first.packages, ("git", "python"))
        self.assertEqual(first.status, "preview_only_blocked")
        self.assertFalse(first.approval_eligible)
        self.assertIsNone(first.storage_estimate_bytes)

    def test_unknown_environment_fails_closed(self):
        evidence = PackageManagerEvidence("termux-pkg", "/bin/pkg", "native", "test")
        with self.assertRaisesRegex(ValueError, "only explicitly selected"):
            build_dependency_plan(["git"], environment="debian", evidence=evidence)

    def test_invalid_package_identifiers_are_rejected(self):
        evidence = PackageManagerEvidence("termux-pkg", "/bin/pkg", "native", "test")
        for package in ("git; rm -rf /", "../git", "", "git install"):
            with self.subTest(package=package), self.assertRaises(ValueError):
                build_dependency_plan([package], environment="native", evidence=evidence)

    def test_missing_manager_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "package_manager_unavailable"):
            build_dependency_plan(["git"], environment="native", evidence=None)


if __name__ == "__main__":
    unittest.main()
