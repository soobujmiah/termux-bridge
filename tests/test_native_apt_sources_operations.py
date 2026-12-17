import unittest
from types import SimpleNamespace

from termux_bridge.native_apt_sources import (
    parse_sources_text, parse_index_targets, map_source_to_index,
)
from termux_bridge.native_apt_operations import preview_apt_operation, plan_external_installer


class NativeAptSourceTests(unittest.TestCase):
    def test_one_line_list(self):
        src = parse_sources_text("deb [arch=arm64] https://packages.example/termux stable main\n",
                                 source_file="sources.list")
        self.assertEqual((src[0].uri, src[0].suite, src[0].components), 
                         ("https://packages.example/termux", "stable", ("main",)))

    def test_deb822_sources_and_disabled(self):
        text = ("Types: deb\nURIs: https://packages.example/termux\nSuites: stable\n"
                "Components: main\nArchitectures: arm64\nSigned-By: /prefix/etc/apt/keyrings/termux.gpg\n\n"
                "Types: deb\nURIs: https://disabled.example/repo\nSuites: stable\n"
                "Components: main\nEnabled: no\n")
        src = parse_sources_text(text, source_file="custom.sources")
        self.assertEqual(len(src), 1)
        self.assertEqual(src[0].signed_by, "/prefix/etc/apt/keyrings/termux.gpg")

    def test_apt_config_paths_resolve_against_apt_parent_directories(self):
        from termux_bridge.native_apt_sources import parse_apt_configuration
        config = '''
Dir "/data/data/com.termux/files/usr";
Dir::Etc "etc/apt";
Dir::Etc::sourcelist "sources.list";
Dir::Etc::sourceparts "sources.list.d";
Dir::State "var/lib/apt";
Dir::State::lists "lists";
APT::Architecture "aarch64";
APT::Architectures "all";
'''
        parsed = parse_apt_configuration(config, prefix="/data/data/com.termux/files/usr")
        self.assertEqual(parsed.source_list, "/data/data/com.termux/files/usr/etc/apt/sources.list")
        self.assertEqual(parsed.source_parts, "/data/data/com.termux/files/usr/etc/apt/sources.list.d")
        self.assertEqual(parsed.lists_directory, "/data/data/com.termux/files/usr/var/lib/apt/lists")
        self.assertEqual(parsed.architectures, ("aarch64", "all"))

    def test_index_targets_and_package_origin_are_bound_exactly(self):
        from termux_bridge.native_apt_sources import map_package_origin_to_index
        source = parse_sources_text("deb https://packages.example/termux stable main\\n")[0]
        target = parse_index_targets(
            "URI: https://packages.example/termux\\nSuite: stable\\nComponent: main\\n"
            "Architecture: aarch64\\nFilename: /prefix/lists/Packages.xz\\n"
            "MetaKey: main/binary-aarch64/Packages\\nIdentifier: Packages\\n"
        )
        result = map_package_origin_to_index(
            "https://packages.example/termux", (source,), target, architecture="aarch64"
        )
        self.assertEqual(result["status"], "mapped")
        self.assertEqual(result["index"]["meta_key"], "main/binary-aarch64/Packages")
        foreign = map_package_origin_to_index(
            "https://evil.example/repo", (source,), target, architecture="aarch64"
        )
        self.assertEqual(foreign["status"], "blocked")

    def test_only_exactly_one_index_target_maps(self):
        src = parse_sources_text("deb https://packages.example/termux stable main\n")[0]
        target = ("URI: https://packages.example/termux\nSuite: stable\nComponent: main\n"
                  "Architecture: arm64\nFilename: /prefix/var/lib/apt/lists/Packages.xz\n"
                  "MetaKey: main/binary-arm64/Packages\nIdentifier: Packages\n")
        parsed = parse_index_targets(target)
        self.assertEqual(map_source_to_index(src, parsed, component="main", architecture="arm64")["status"], "mapped")
        self.assertEqual(map_source_to_index(src, (), component="main", architecture="arm64")["status"], "blocked")
        self.assertEqual(map_source_to_index(src, parsed + parsed, component="main", architecture="arm64")["blockers"],
                         ["apt_index_target_ambiguous"])


class NativeAptOperationTests(unittest.TestCase):
    def test_remove_is_simulation_only(self):
        calls = []
        def run(argv, timeout):
            calls.append(argv)
            return SimpleNamespace(returncode=0, stdout="Remv old-package [1.0]\n")
        result = preview_apt_operation("remove", ["old-package"], run=run)
        self.assertEqual(calls[0][:3], ["apt-get", "-s", "--no-install-recommends"])
        self.assertFalse(result.approval_eligible)
        self.assertIn("cryptographic_repository_provenance_not_attested", result.blockers)

    def test_purge_is_explicitly_flagged(self):
        result = preview_apt_operation("purge", ["old-package"],
            run=lambda argv, timeout: SimpleNamespace(returncode=0, stdout="Remv old-package [1.0]\n"))
        self.assertIn("purge_removes_package_configuration", result.blockers)

    def test_invalid_package_rejected(self):
        with self.assertRaises(ValueError):
            preview_apt_operation("remove", ["x;id"], run=lambda *a, **k: None)

    def test_external_installer_never_executes(self):
        plan = plan_external_installer("https://example.org/install.sh")
        self.assertEqual(plan["execution"], "disabled")
        self.assertIn("curl_pipe_shell", plan["forbidden_shortcuts"])
        self.assertFalse(plan["approval_eligible"])

    def test_external_installer_rejects_http_and_bad_pin(self):
        with self.assertRaises(ValueError):
            plan_external_installer("http://example.org/install.sh")
        with self.assertRaises(ValueError):
            plan_external_installer("https://example.org/install.sh", expected_sha256="123")


if __name__ == "__main__":
    unittest.main()
