"""Validate the public-facing scaffold without SDK, network, or device access."""

import argparse
import hashlib
import json
from xml.etree import ElementTree
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import unittest
from urllib.parse import unquote, urlsplit


REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_FILES = (
    "README.md", "AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "SECURITY.md", "CHANGELOG.md",
    "LICENSE", "NOTICE", "CODE_OF_CONDUCT.md", ".github/CODEOWNERS",
    ".github/ISSUE_TEMPLATE/bug_report.md", ".github/ISSUE_TEMPLATE/documentation.md",
    "MODULE.bazel", "MODULE.bazel.lock", "BUILD.bazel", ".bazelrc", ".bazelversion",
    "docs/README.md", "docs/overview/README.md", "docs/getting-started/README.md",
    "docs/hardware/README.md", "docs/hardware/sensors.md",
    "docs/hardware/quadruped-common/sensors.md", "docs/robots/README.md",
    "docs/robots/foot_quadruped/README.md", "docs/robots/wheel_quadruped/README.md",
    "docs/robots/quadruped-common/connection.md",
    "docs/robots/quadruped-common/assets/wired-connection.png",
    "docs/robots/foot_humanoid/README.md",
    "docs/development/README.md", "docs/interfaces/README.md", "docs/guides/README.md",
    "docs/interfaces/agent/README.md", "docs/interfaces/agent/http-mcp.md",
    "docs/interfaces/agent/customization.md", "docs/interfaces/agent/content-api.md",
    "docs/interfaces/agent/mcp-config.md",
    "docs/guides/agent-integration.md",
    "docs/guides/mapping-localization.md",
    "docs/guides/user-autostart.md",
    "docs/troubleshooting/README.md", "schemas/README.md",
    "packages/README.md", "packages/aorta/README.md", "packages/aorta/python/README.md",
    "recipes/README.md", "recipes/device-info/README.md",
    "recipes/subscribe-state/README.md", "recipes/service-call/README.md",
    "blueprints/README.md",
    "skills/README.md", "tools/README.md", "docker/README.md", "docker/compose.yaml",
    ".devcontainer/devcontainer.json", ".github/workflows/scaffold.yml",
    "tests/README.md", "docs/compatibility.md",
    "docs/agents/README.md", "catalog/README.md", "catalog/capabilities.json",
    "skills/vbot-dev-setup/SKILL.md", "tools/check_environment.py", "tools/vbot_catalog.py",
    "tests/test_agent_workspace.py", "tests/agent-scenarios/README.md",
    "docs/getting-started/device-environment.md", "docs/interfaces/aorta-ros2.md",
    "docs/interfaces/perception.md", "docs/interfaces/audio.md",
    "docs/interfaces/sensors.md", "docs/interfaces/cameras.md", "docs/interfaces/locomotion.md",
    "docs/interfaces/system-peripherals.md", "docs/interfaces/rcp.md",
    "tools/check_device_environment.py",
)


def tracked_files():
    result = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-z"], capture_output=True)
    if result.returncode == 0 and result.stdout:
        names = result.stdout.decode().split("\0")
        return [REPO_ROOT / name for name in names if name and (REPO_ROOT / name).is_file()]
    # Bazel runfiles are not a Git checkout; walk the declared tree instead.
    skipped = (".git", ".agents", ".claude", "artifacts", ".venv", "dist", "__pycache__")
    return sorted(
        path for path in REPO_ROOT.rglob("*")
        if path.is_file() and not any(
            part in skipped or part.startswith("bazel-") for part in path.relative_to(REPO_ROOT).parts
        )
    )


def tracked_text_files():
    files = []
    for path in tracked_files():
        data = path.read_bytes()
        if b"\0" in data:
            continue
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        files.append(path)
    return files


def markdown_files():
    return sorted(
        path for path in REPO_ROOT.rglob("*.md")
        if not any(
            part in (".git", ".agents", ".claude", "artifacts", ".venv", "dist") or part.startswith("bazel-")
            for part in path.relative_to(REPO_ROOT).parts
        )
    )


def translation_path(path):
    if path.name.endswith(".zh-CN.md"):
        return path.with_name(path.name.removesuffix(".zh-CN.md") + ".md")
    return path.with_name(path.stem + ".zh-CN.md")


def language_navigation(path):
    target = translation_path(path)
    link = target.name
    # Template links must also work after GitHub inserts them into an issue or PR.
    if path.name.startswith("pull_request_template.") or path.parent.name == "ISSUE_TEMPLATE":
        link = "https://github.com/VitaDynamics/vbot-lab/blob/main/" + target.relative_to(REPO_ROOT).as_posix()
    if path.name.endswith(".zh-CN.md"):
        return f'<p align="center"><a href="{link}">English</a> | 中文</p>'
    return f'<p align="center">English | <a href="{link}">中文</a></p>'


def document_links(content):
    return (
        re.findall(r"\[[^\]]*\]\(([^)]+)\)", content)
        + re.findall(r'''(?:href|src)=["']([^"']+)["']''', content)
    )


class RepositoryChecks(unittest.TestCase):
    def test_collaboration_templates_and_code_of_conduct(self):
        for suffix in (".md", ".zh-CN.md"):
            conduct = (REPO_ROOT / f"CODE_OF_CONDUCT{suffix}").read_text()
            self.assertIn("mailto:vbot-edu@vbot.cn", document_links(conduct))
            self.assertIn(f"SECURITY{suffix}", document_links(conduct))
            contributing = (REPO_ROOT / f"CONTRIBUTING{suffix}").read_text()
            self.assertIn(f"CODE_OF_CONDUCT{suffix}", document_links(contributing))
            for name in ("bug_report", "documentation"):
                path = REPO_ROOT / f".github/ISSUE_TEMPLATE/{name}{suffix}"
                body = path.read_text()
                frontmatter = re.match(r"\A---\n(.*?)\n---\n", body, re.S)
                self.assertIsNotNone(frontmatter)
                # These templates intentionally use only simple scalar YAML metadata.
                metadata = dict(line.split(": ", 1) for line in frontmatter[1].splitlines())
                self.assertEqual(set(metadata), {"name", "about", "title", "labels", "assignees"})
                self.assertTrue(metadata["name"].strip())
                self.assertTrue(metadata["about"].strip())
                self.assertIn("mailto:vbot-edu@vbot.cn", document_links(body))
                self.assertTrue(any(link.startswith("https://forum.vbot.cn/")
                                    for link in document_links(body)))
                self.assertEqual(len(re.findall(r"^- \[ \]", body, re.M)), 3)
                self.assertIn(language_navigation(path), body)

    def test_collaboration_checks_and_merge_instructions(self):
        workflow = (REPO_ROOT / ".github/workflows/scaffold.yml").read_text()
        self.assertIn("permissions:\n  contents: read\n", workflow)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("  repository-layout:", workflow)
        self.assertIn("runs-on: ubuntu-22.04", workflow)
        self.assertNotIn("pull_request_target", workflow)
        self.assertNotIn("secrets.", workflow)
        self.assertNotIn("self-hosted", workflow)
        actions = re.findall(r"uses:\s+(\S+)", workflow)
        self.assertTrue(actions)
        for action in actions:
            self.assertRegex(action, r"^[\w./-]+@[0-9a-f]{40}$")
        self.assertIn("python3 tools/run_checks.py --scope repository", workflow)
        self.assertIn("docker compose -f docker/compose.yaml run --rm --no-deps -T dev python3 tools/run_checks.py --scope recipes", workflow)
        checks = json.loads((REPO_ROOT / "catalog/checks.json").read_text())["groups"]
        self.assertIn("tests/test_release.py", checks["repository"]["checks"])
        self.assertNotIn("tests/test_recipes.py", checks["repository"]["checks"])
        for suffix in (".md", ".zh-CN.md"):
            guide = (REPO_ROOT / f".github/WORKFLOWS{suffix}").read_text()
            self.assertIn("python3 tools/run_checks.py --scope repository", guide)
            self.assertIn("python3 tools/run_checks.py --scope recipes", guide)
            for value in ("repository-layout", "Squash and merge", "`main`", "`V*`", "`edu-sdk-*`"):
                self.assertIn(value, guide)
            self.assertIn("CODEOWNERS", document_links(guide))

    def test_version_iterations_have_a_separate_release_boundary(self):
        workflow = (REPO_ROOT / ".github/workflows/scaffold.yml").read_text()
        config = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        self.assertIn("branches: [main, 'release/**', 'pre_release/**']", workflow)
        self.assertNotIn("tags:", workflow)
        self.assertNotIn("gh release", workflow)
        for suffix in (".md", ".zh-CN.md"):
            guide = (REPO_ROOT / f".github/WORKFLOWS{suffix}").read_text()
            for value in (config["workspace"]["branch"], config["workspace"].get("tag"),
                          config["robots"]["foot_quadruped"]["application_version"]):
                if value is not None:
                    self.assertIn(value, guide)
            for name in (".github/WORKFLOWS", "catalog/release", "docs/compatibility"):
                document = (REPO_ROOT / f"{name}{suffix}").read_text()
                self.assertNotRegex(document, r"`null`|no source tag recorded|source tag (?:is )?not yet recorded|尚未登记源码 tag|源码 tag 尚未登记|待定")
            for name in ("AGENTS", "CONTRIBUTING", "catalog/release"):
                document = (REPO_ROOT / f"{name}{suffix}").read_text()
                self.assertIn("pre_release/V<major>.<minor>.<patch>.X", document)
                self.assertIn(f".github/WORKFLOWS{suffix}", document)

    def test_workspace_documentation_has_one_project_identity(self):
        visibility_label = re.compile(
            r"\b(?:private|internal)\s+(?:repositories?|versions?|iterations?|staging)\b"
            r"|\bprivate\s+`?pre_release"
            r"|私有(?:仓库|版本|环境|迭代|长期)|内部(?:仓库|研发预览)",
            re.IGNORECASE,
        )
        for suffix in (".md", ".zh-CN.md"):
            for name in ("AGENTS", "CONTRIBUTING", "CHANGELOG", "catalog/release", ".github/WORKFLOWS"):
                with self.subTest(document=name, language=suffix):
                    self.assertNotRegex((REPO_ROOT / f"{name}{suffix}").read_text(), visibility_label)
        release = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        self.assertEqual(release["sdk"]["repository"], "VitaDynamics/vbot-lab")

    def test_iteration_updates_are_maintainer_managed_and_scoped_to_a_version_family(self):
        for suffix, permission, family, confirm in (
            (".md", "Only repository maintainers may commit and push updates to repository branches.",
             "version family", "repository maintainer confirms"),
            (".zh-CN.md", "只有仓库维护者可以向仓库分支提交和推送更新",
             "版本族", "仓库维护者确认"),
        ):
            for name in ("AGENTS", "CONTRIBUTING", "catalog/release", ".github/WORKFLOWS"):
                with self.subTest(document=name, language=suffix):
                    text = (REPO_ROOT / f"{name}{suffix}").read_text()
                    self.assertIn(permission, text)
                    self.assertNotRegex(text, r"direct commits and pushes|may commit and push directly|"
                                        r"may be committed directly|do not require a PR|without a required PR|"
                                        r"不要求 PR|可直接提交|允许[^\n]*直接提交")
                    if name != "catalog/release":
                        self.assertIn("fork", text)
            workflow = (REPO_ROOT / f".github/WORKFLOWS{suffix}").read_text()
            self.assertIn(family, workflow)
            self.assertIn("pre_release/V1.6.1.X", workflow)
            self.assertIn(confirm, (REPO_ROOT / f"AGENTS{suffix}").read_text())

    def test_v17_release_notes_match_the_paired_application(self):
        release = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        version = release["robots"]["foot_quadruped"]["application_version"]
        for suffix, reminder in ((".md", "Back up user files"), (".zh-CN.md", "备份机器人上的用户文件")):
            text = (REPO_ROOT / f"CHANGELOG{suffix}").read_text()
            self.assertEqual(len(re.findall(r"^## Rel/V1\.7\.0\b", text, re.MULTILINE)), 1)
            self.assertNotRegex(text, r"(?m)^## (?:Robot application |机器人应用 )V1\.7\.0")
            current = text.split("\n## Rel/V1.7.0", 1)[1].split("\n## ", 1)[0]
            self.assertIn(reminder, current.split("### ", 1)[0])
            self.assertIn("`release/V1.7.0`", current)
            self.assertNotIn("pre_release/", current)
            self.assertEqual(set(re.findall(r"\bV\d+\.\d+\.\d+-\d+\b", current)), {version})
            self.assertIn("catalog/release.json", document_links(current))
            for feature in ("EDU", "DEV", "libaorta_core.so.14", "/light_node/fill_light",
                            "/system/power_saving/set_policy", "/slam/map_asset/", "VlnCommand.max_xvel",
                            "VlnSessionCommand.max_xvel", "NAV_TO_POINT", "JPEG", "/speech/asr_result",
                            "/voice/event", "Python", "C++", "MCP", "VPP"):
                self.assertIn(feature, current)

    def test_formal_release_notes_cover_the_workspace_history(self):
        sections = {
            ".md": ("Development from setup to deployment", "Agent-native workspace and application tools",
                    "Robot interfaces and data", "RCP composition and reusable device resources",
                    "Python/C++ examples and complete applications", "Visualization, robot models and hardware references",
                    "Community, security and collaboration"),
            ".zh-CN.md": ("从环境搭建到设备部署", "Agent-native 工作区与应用工具", "机器人开放接口与数据",
                          "RCP 编排与可复用设备资源", "Python／C++ 示例与完整应用", "可视化、机器人模型与硬件资料",
                          "社区、安全与协作"),
        }
        config = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        for suffix, titles in sections.items():
            notes = (REPO_ROOT / f"CHANGELOG{suffix}").read_text().split("\n## V1.6.0", 1)[0]
            self.assertIn("## Rel/V1.6.0", notes)
            self.assertNotIn(config["sdk"]["aorta_version"], notes)
            self.assertNotIn(config["sdk"]["release_tag"], notes)
            # Check the original release independently of features mentioned in later releases.
            notes = notes.split("\n## Rel/V1.6.0", 1)[1]
            self.assertIn("release/V1.6.0", notes)
            for title in titles:
                self.assertIn("### " + title, notes)
            for feature in ("vbot-dev-setup", "vbot-app-dev", "vbot-diagnose", "/userdata/vbot/init.sh",
                            "DagPresetRef", "DagSpec", "NodeCommand", "HTTP MCP", "Foxglove", "Vbot Viewer", "Apache-2.0"):
                self.assertIn(feature, notes)

    def test_application_entrypoints_select_the_configured_branch(self):
        config = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        branch = config["workspace"]["branch"]
        for suffix in (".md", ".zh-CN.md"):
            for name in ("README", "AGENTS", "docs/agents/README", "docs/getting-started/README"):
                content = (REPO_ROOT / f"{name}{suffix}").read_text()
                self.assertIn(branch, content)
                self.assertNotRegex(content, r"git checkout (?:V\d|Rel/)")
                checkouts = re.findall(r"git checkout ([A-Za-z0-9_./-]+)", content)
                self.assertTrue(all(ref == branch for ref in checkouts), checkouts)
            homepage = (REPO_ROOT / f"README{suffix}").read_text()
            self.assertIn("git checkout " + branch, homepage)
            self.assertIn(f"CHANGELOG{suffix}", document_links(homepage))
            for language in ("python", "cpp"):
                template = (REPO_ROOT / f"templates/{language}-app/README{suffix}").read_text()
                self.assertIn("https://github.com/VitaDynamics/vbot-lab/blob/" + branch + "/", template)
                self.assertNotIn("https://github.com/VitaDynamics/vbot-lab/blob/main/", template)

    def test_model_and_mounting_resource_licenses(self):
        notice = (REPO_ROOT / "NOTICE").read_text()
        for directory in ("assets/robots/foot_quadruped/",
                          "docs/hardware/quadruped-common/assets/back-mounting/"):
            self.assertIn(directory, notice)
        for suffix in (".md", ".zh-CN.md"):
            for name in ("assets/robots/foot_quadruped/README",
                         "docs/hardware/quadruped-common/back-mounting"):
                content = (REPO_ROOT / f"{name}{suffix}").read_text()
                self.assertIn("Apache-2.0", content)
                self.assertIn("../../../LICENSE", document_links(content))
                self.assertIn("../../../NOTICE", document_links(content))

    def test_security_contact_and_maintainer_routing(self):
        for suffix in (".md", ".zh-CN.md"):
            security = (REPO_ROOT / f"SECURITY{suffix}").read_text()
            community = (REPO_ROOT / f"docs/community/README{suffix}").read_text()
            contributing = (REPO_ROOT / f"CONTRIBUTING{suffix}").read_text()
            for content in (security, community):
                self.assertIn("mailto:vbot-edu@vbot.cn", document_links(content))
            self.assertIn(".github/CODEOWNERS", document_links(security))
            self.assertIn(".github/CODEOWNERS", document_links(contributing))
            self.assertIn(f"SECURITY{suffix}", document_links(contributing))
            self.assertNotIn("contact has not yet been published", security)
            self.assertNotIn("尚未公布专门的安全报告联系方式", security)
        codeowners = (REPO_ROOT / ".github/CODEOWNERS").read_text()
        rules = [line.split() for line in codeowners.splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0][0], "*")
        owners = rules[0][1:]
        self.assertTrue(owners)
        self.assertEqual(len(owners), len(set(owners)))
        self.assertTrue(all(re.fullmatch(r"@[A-Za-z0-9][A-Za-z0-9-]*", owner)
                            for owner in owners))

    def test_technical_support_uses_the_team_mailbox(self):
        for suffix, row_label in ((".md", "Technical support by email"),
                                  (".zh-CN.md", "技术支持邮件")):
            for page in ("README", "CONTRIBUTING", "SECURITY", "docs/community/README"):
                content = (REPO_ROOT / f"{page}{suffix}").read_text()
                self.assertIn("mailto:vbot-edu@vbot.cn", document_links(content))
            community = (REPO_ROOT / f"docs/community/README{suffix}").read_text()
            row = next(line for line in community.splitlines()
                       if line.startswith(f"| {row_label} |"))
            self.assertIn("mailto:vbot-edu@vbot.cn", document_links(row))
            self.assertIn(f"../../SECURITY{suffix}", document_links(community))

    def test_support_guidance_prioritizes_forum_search(self):
        for suffix, search_hint in ((".md", "search the forum first"),
                                    (".zh-CN.md", "优先在论坛搜索")):
            for page in ("README", "CONTRIBUTING", "docs/community/README"):
                with self.subTest(page=page, suffix=suffix):
                    content = (REPO_ROOT / f"{page}{suffix}").read_text().casefold()
                    self.assertIn(search_hint, content)
                    self.assertLess(content.index(search_hint),
                                    content.index("mailto:vbot-edu@vbot.cn"))

    def test_device_sn_guidance_is_email_only(self):
        for suffix, sn_label, email_hint, privacy_hint in (
                (".md", "device serial number (SN)", "When emailing support", "For public posts, remove"),
                (".zh-CN.md", "设备序列号（SN）", "邮件反馈时建议附上", "公开发帖前，移除")):
            for page in ("README", "docs/community/README"):
                with self.subTest(page=page, suffix=suffix):
                    content = (REPO_ROOT / f"{page}{suffix}").read_text()
                    self.assertIn(sn_label, content)
                    self.assertIn(email_hint, content)
                    self.assertIn("GitHub", content)
            community = (REPO_ROOT / f"docs/community/README{suffix}").read_text()
            privacy_line = next(line for line in community.splitlines() if privacy_hint in line)
            self.assertIn("SN", privacy_line)
            public_template = "\n".join(line for line in community.splitlines() if line.startswith(">"))
            self.assertNotRegex(public_template, r"\bSN\b|序列号")

    def test_compatibility_docs_live_in_developer_guide(self):
        self.assertFalse((REPO_ROOT / "release").exists())
        for suffix in (".md", ".zh-CN.md"):
            guide = REPO_ROOT / f"docs/compatibility{suffix}"
            content = guide.read_text()
            links = document_links(content)
            self.assertIn("https://github.com/VitaDynamics/vbot-lab/releases", links)
            for artifact in ("EDU_SDK_MANIFEST.json", "SHA256SUMS"):
                self.assertIn(artifact, content)
            for language in ("python", "cpp"):
                self.assertIn(f"../packages/aorta/{language}/README{suffix}", links)
            for origin in ("README", "AGENTS", "docs/README", "catalog/README",
                           "packages/README", "schemas/README", "docs/getting-started/README"):
                source = REPO_ROOT / f"{origin}{suffix}"
                targets = [(source.parent / link).resolve()
                           for link in document_links(source.read_text())
                           if not urlsplit(link).scheme]
                self.assertIn(guide.resolve(), targets, origin)

    def test_documented_application_target_matches_catalog(self):
        profile = json.loads((REPO_ROOT / "catalog/robots/foot_quadruped.json").read_text())
        self.assertEqual(profile["application_version"], "V1.7.0-9")
        self.assertEqual(profile["supported_application_versions"], ["V1.7.0-9"])
        pages = (
            "README", "AGENTS", "catalog/README", "docs/compatibility", "recipes/README",
            "catalog/release", "CHANGELOG", ".github/WORKFLOWS",
            "docs/robots/foot_quadruped/README", "docs/interfaces/README",
            "docs/interfaces/aorta-ros2", "docs/interfaces/audio", "docs/interfaces/perception",
            "docs/interfaces/agent/README", "docs/interfaces/agent/customization",
            "docs/getting-started/README", "blueprints/health-monitor/README",
            "blueprints/health-monitor/cpp/README", "templates/python-app/README",
            "templates/cpp-app/README",
        )
        for suffix in (".md", ".zh-CN.md"):
            for name in pages:
                with self.subTest(page=name, language=suffix):
                    content = (REPO_ROOT / f"{name}{suffix}").read_text()
                    if name == ".github/WORKFLOWS":
                        content = "\n".join(
                            line for line in content.splitlines()
                            if not line.startswith("| `V1.6.0.15` |")
                        )
                    for version in profile["supported_application_versions"]:
                        self.assertIn(version, content)
                    self.assertNotRegex(content, r"(?:minimum[^\n]*version[^\n]*not yet published|最低[^\n]*版本尚未公布|尚未公布最低)")
            matrix = (REPO_ROOT / f"docs/compatibility{suffix}").read_text()
            self.assertNotIn("v5.0.21-", matrix)
            self.assertIn("../catalog/release.json", document_links(matrix))
            self.assertIn(f"../catalog/release{suffix}", document_links(matrix))
            self.assertNotRegex(matrix, r"vbot-agent-harness[^\n]*`v\d")
            self.assertNotRegex(matrix, r"(?:ROS 2 bridge|ROS 2桥接)[^\n]*`20\d\d\.")
            self.assertIn("aorta topic echo /ota_version --count 1", matrix)

    def test_document_download_links_match_release_configuration(self):
        release = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        expected = release["sdk"]["repository"]
        for path in markdown_files():
            for repository in re.findall(r"github\.com[:/](VitaDynamics/vbot-lab[^/#\s)\"<>]*)",
                                         path.read_text()):
                self.assertEqual(repository.removesuffix(".git"), expected, str(path))

    def test_public_interfaces_have_family_usage_references(self):
        families = {
            "audio": ("/audio/play_pcm", "/speech_control"),
            "locomotion": ("/locomotion/control_enable", "/function/following"),
            "system-peripherals": ("/ota_version", "/system/power_saving/enable"),
        }
        for suffix in (".md", ".zh-CN.md"):
            index = (REPO_ROOT / f"docs/interfaces/README{suffix}").read_text()
            mapping = (REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}").read_text()
            for family, routes in families.items():
                self.assertIn(f"{family}{suffix}", document_links(index))
                content = (REPO_ROOT / f"docs/interfaces/{family}{suffix}").read_text()
                for route in routes:
                    with self.subTest(language=suffix, route=route):
                        self.assertIn(f"`{route}`", mapping)
                        self.assertIn(f"`{route}`", content)
            recipe = (REPO_ROOT / f"recipes/system-peripherals/README{suffix}").read_text()
            self.assertIn("--stream version", recipe)

    def test_compatibility_status_matches_available_workflows(self):
        for suffix in (".md", ".zh-CN.md"):
            matrix = (REPO_ROOT / f"docs/compatibility{suffix}").read_text()
            blueprint_row = next(line for line in matrix.splitlines()
                                 if line.startswith("| [VBOT Blueprints]"))
            self.assertIn("Python", blueprint_row)
            self.assertIn("C++", blueprint_row)
            self.assertNotRegex(blueprint_row, r"(?i)planned|no runnable|规划中|无可运行")
            for workflow in ("vbot-dev-setup", "vbot-app-dev", "vbot-diagnose"):
                self.assertIn(f"`{workflow}`", matrix)
                self.assertTrue((REPO_ROOT / f"skills/{workflow}/SKILL.md").is_file())
            release = (REPO_ROOT / f"catalog/release{suffix}").read_text()
            self.assertNotIn("The image digest has not yet been recorded", release)
            self.assertNotIn("镜像 digest 尚未记录", release)

    def test_back_mounting_reference_and_drawing_integrity(self):
        directory = REPO_ROOT / "docs/hardware/quadruped-common"
        assets = directory / "assets/back-mounting"
        # Preserve the reviewed engineering drawings and CAD geometry. PDFs have
        # export-workstation metadata removed; no PDF/CAD dependency is needed in CI.
        digests = {
            "back-mounting-holes.pdf": "d539f40de55118cecf5f91bedd78257d0be54f3fcf8d559b02eb19b14e6fc0ba",
            "arm-adapter-plate.pdf": "b4bd4e96aed0406d1582bded182eddde0cf9be54c0c78712e249ccdbd5713018",
            "arm-adapter-plate.step": "3f938b77ecb12e22f6b328a67bc5d5af603f591f1fe06600887e89815b6cb43e",
            "arm-installation.jpeg": "9a205a35bb39b070d9390a961aa303f08c2984851d526c6d5f92b8d878b3dc85",
        }
        self.assertEqual(sorted(p.name for p in assets.iterdir()), sorted(digests))
        for name, digest in digests.items():
            with self.subTest(asset=name):
                self.assertEqual(hashlib.sha256((assets / name).read_bytes()).hexdigest(), digest)

        dimensions = []
        for suffix in (".md", ".zh-CN.md"):
            guide = directory / f"back-mounting{suffix}"
            content = guide.read_text()
            links = document_links(content)
            for name in digests:
                self.assertIn(f"assets/back-mounting/{name}", links)
            self.assertIn(f"../../../assets/robots/README{suffix}", links)
            self.assertIn(f"../../community/README{suffix}", links)
            for identifier in ("foot_quadruped", "wheel_quadruped", "foot_humanoid",
                               "M4×12", "M5×10", "M5-6H", "Ø4.50", "Ø4.20"):
                self.assertIn(identifier, content)
            dimensions.append(re.findall(r"(?<![A-Za-z0-9])[-+]?\d+(?:\.\d+)?", content))
            for origin in (f"AGENTS{suffix}", f"docs/hardware/README{suffix}",
                           f"docs/robots/foot_quadruped/README{suffix}",
                           f"docs/robots/wheel_quadruped/README{suffix}"):
                source = REPO_ROOT / origin
                targets = [(source.parent / link).resolve()
                           for link in document_links(source.read_text())
                           if not urlsplit(link).scheme]
                self.assertIn(guide.resolve(), targets, origin)
            self.assertFalse((REPO_ROOT / f"docs/hardware/foot_quadruped/back-mounting{suffix}").exists())
            bipedal = (REPO_ROOT / f"docs/robots/foot_humanoid/README{suffix}").read_text()
            self.assertFalse(any("back-mounting" in link for link in document_links(bipedal)))
        self.assertEqual(dimensions[0], dimensions[1], "Keep dimensions and fastener counts aligned")

    def test_viewer_guide_is_discoverable_and_separate_from_live_data(self):
        images = []
        for suffix in (".md", ".zh-CN.md"):
            guide = REPO_ROOT / f"docs/guides/vbot-viewer{suffix}"
            content = guide.read_text()
            links = document_links(content)
            self.assertIn("https://vbot-viewer.vitarobot.cc/?model=VbotBaboEDU", links)
            self.assertIn(f"foxglove{suffix}", links)
            self.assertIn(f"../community/README{suffix}", links)
            self.assertIn(f"../../assets/robots/foot_quadruped/README{suffix}", links)
            self.assertIn("URDF", content)
            self.assertIn("MJCF", content)
            self.assertIn("Ctrl+S", content)
            self.assertIn("Ctrl+Shift+S", content)
            image_paths = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", content)
            self.assertEqual(image_paths, ["assets/vbot-viewer/overview.jpg"])
            images.append(image_paths)
            for origin in (f"README{suffix}", f"AGENTS{suffix}", f"docs/README{suffix}",
                           f"docs/guides/README{suffix}", f"docs/guides/foxglove{suffix}",
                           f"docs/getting-started/README{suffix}",
                           f"docs/robots/foot_quadruped/README{suffix}"):
                source = REPO_ROOT / origin
                targets = [(source.parent / link).resolve()
                           for link in document_links(source.read_text())
                           if not urlsplit(link).scheme]
                self.assertIn(guide.resolve(), targets, origin)
        self.assertEqual(images[0], images[1])
        self.assertTrue((REPO_ROOT / "docs/guides/assets/vbot-viewer/overview.jpg").is_file())

    def test_robot_models_bundle_foot_quadruped_urdf(self):
        root = REPO_ROOT / "assets/robots"
        self.assertEqual(sorted(p.name for p in root.iterdir() if p.is_dir()), ["foot_quadruped"])
        model = root / "foot_quadruped"
        metadata = json.loads((model / "model.json").read_text())
        self.assertEqual(metadata["format_version"], 1)
        self.assertEqual(metadata["robot_type"], model.name)
        self.assertEqual(metadata["model_id"], "VbotBaboEDU")
        self.assertEqual(metadata["availability"], "bundled")
        self.assertEqual(metadata["urdf"], "urdf/VbotBaboEDU.urdf")
        self.assertEqual(metadata["model_license"], "Apache-2.0")
        self.assertEqual(metadata["textures"], [])
        self.assertEqual(metadata["viewer_url"], "https://vbot-viewer.vitarobot.cc/?model=VbotBaboEDU")
        self.assertFalse((model / "vbot_babo_edu").exists())
        self.assertFalse((model / "textures").exists())
        self.assertTrue((model / metadata["urdf"]).is_file())
        self.assertEqual(sorted(metadata["meshes"]),
                         sorted(f"meshes/{p.name}" for p in (model / "meshes").iterdir()))
        referenced = set()
        for urdf in (model / "urdf").glob("*.urdf"):
            for mesh in ElementTree.parse(urdf).getroot().iter("mesh"):
                filename = mesh.get("filename")
                self.assertTrue(filename.startswith("package://VbotBaboEDU/meshes/"), filename)
                referenced.add(filename.removeprefix("package://VbotBaboEDU/"))
        self.assertEqual(referenced, set(metadata["meshes"]))
        for suffix in (".md", ".zh-CN.md"):
            self.assertIn("bundled", (model / f"README{suffix}").read_text())
            self.assertIn("model.json", document_links((model / f"README{suffix}").read_text()))
        self.assertIn("//assets/robots/foot_quadruped:repository_files", (REPO_ROOT / "BUILD.bazel").read_text())

    def test_community_entry_points_and_issue_chooser(self):
        urls = ["https://forum.vbot.cn/c/help/9", "https://forum.vbot.cn/c/skills-agent/8",
                "https://forum.vbot.cn/c/ideas/7"]
        chooser = (REPO_ROOT / ".github/ISSUE_TEMPLATE/config.yml").read_text()
        self.assertIn("blank_issues_enabled: true", chooser)
        self.assertEqual(re.findall(r"^\s+url:\s+(\S+)$", chooser, re.M),
                         urls + ["mailto:vbot-edu@vbot.cn",
                                 "https://github.com/VitaDynamics/vbot-lab/security/policy"])
        for suffix in (".md", ".zh-CN.md"):
            guide = REPO_ROOT / f"docs/community/README{suffix}"
            content = guide.read_text()
            links = document_links(content)
            for url in urls + ["https://forum.vbot.cn/", "https://forum.vbot.cn/guidelines",
                               "https://github.com/VitaDynamics/vbot-lab/issues"]:
                self.assertIn(url, links)
            self.assertIn(f"../../SECURITY{suffix}", links)
            # The feedback template is translated prose, not an executable example.
            self.assertEqual(len(re.findall(r"^> - \*\*", content, re.M)), 9)
            for origin in (f"README{suffix}", f"AGENTS{suffix}", f"CONTRIBUTING{suffix}",
                           f"docs/README{suffix}", f"docs/troubleshooting/README{suffix}",
                           f"docs/guides/vbot-viewer{suffix}"):
                source = REPO_ROOT / origin
                targets = [(source.parent / link).resolve()
                           for link in document_links(source.read_text())
                           if not urlsplit(link).scheme]
                self.assertIn(guide.resolve(), targets, origin)

    def test_user_autostart_examples_and_navigation(self):
        for suffix in (".md", ".zh-CN.md"):
            guide = REPO_ROOT / f"docs/guides/user-autostart{suffix}"
            text = guide.read_text()
            blocks = re.findall(r"```(bash|sh)\n(.*?)```", text, re.DOTALL)
            self.assertTrue(blocks)
            for shell, block in blocks:
                result = subprocess.run([shell, "-n"], input=block, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotRegex(block, r"\b(?:sudo|reboot|shutdown|systemctl|pkill|killall)\b")
            launcher = next(block for _, block in blocks if block.startswith("#!/bin/bash\n"))
            self.assertIn("source /opt/vita/ros/humble/setup.bash || exit 1", launcher)
            self.assertIn("source /opt/vita/aorta/ros/local_setup.bash || exit 1", launcher)
            self.assertNotIn(".bashrc", launcher)
            self.assertIn("cd /userdata/vbot/apps/my_app || exit 1", launcher)
            self.assertIn("flock -n 9", launcher)
            self.assertIn("exec python3 -u /userdata/vbot/apps/my_app/main.py", launcher)
            # A failed environment load must stop before the device paths or application
            # are accessed. The stub makes this an entirely local, offline check.
            failure = subprocess.run(
                ["bash", "--noprofile", "--norc"],
                input="source() { return 1; }\n" + launcher,
                capture_output=True, text=True,
            )
            self.assertEqual(failure.returncode, 1)
            self.assertEqual(failure.stderr, "")
            entry = next(block for shell, block in blocks if shell == "sh")
            self.assertIn("nohup /bin/bash /userdata/vbot/apps/my_app/start.sh", entry)
            self.assertIn("</dev/null >>/userdata/vbot/apps/my_app/logs/startup.log 2>&1 &", entry)
            self.assertNotIn("source ", entry)
            for origin in (f"AGENTS{suffix}", f"catalog/README{suffix}",
                           f"docs/guides/README{suffix}", f"docs/development/README{suffix}",
                           f"docs/getting-started/device-environment{suffix}"):
                source = REPO_ROOT / origin
                targets = [(source.parent / link).resolve()
                           for link in document_links(source.read_text())]
                self.assertIn(guide.resolve(), targets, origin)

    def test_apache_license_and_notices(self):
        # Unmodified text from https://www.apache.org/licenses/LICENSE-2.0.txt.
        # Project-specific attribution is checked separately below.
        copyright_notice = "Copyright (c) 2026 VitaDynamics"
        license_bytes = (REPO_ROOT / "LICENSE").read_bytes()
        self.assertEqual(
            hashlib.sha256(license_bytes).hexdigest(),
            "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        )
        notice = (REPO_ROOT / "NOTICE").read_text()
        self.assertIn("VBOT Lab", notice)
        self.assertEqual(notice.splitlines()[1], copyright_notice)
        self.assertIn("Apache License, Version 2.0", notice)
        for name in ("README.md", "README.zh-CN.md", "CONTRIBUTING.md", "CONTRIBUTING.zh-CN.md"):
            with self.subTest(document=name):
                text = (REPO_ROOT / name).read_text()
                if name in ("README.md", "README.zh-CN.md"):
                    self.assertIn(copyright_notice, text.splitlines())
                self.assertIn("Apache-2.0", text)
                self.assertIn("LICENSE", document_links(text))
                self.assertIn("NOTICE", document_links(text))
                self.assertNotIn("an open-source license has not yet been provided", text)
                self.assertNotIn("尚未提供开源许可证", text)

    def test_usage_guides_do_not_embed_device_acceptance_reports(self):
        report_content = re.compile(
            r"^#{1,6}\s+[^\n]*(?:acceptance|verification results|验收|验证结论)"
            r"|peak-to-peak|峰峰值",
            re.IGNORECASE | re.MULTILINE,
        )
        for folder in ("docs/guides", "docs/interfaces"):
            for path in sorted((REPO_ROOT / folder).rglob("*.md")):
                with self.subTest(document=str(path.relative_to(REPO_ROOT))):
                    self.assertNotRegex(path.read_text(), report_content)

    def test_distributable_files_exclude_sensitive_metadata(self):
        forbidden = re.compile(
            r"https?://[^\s)>]*\.(?:feishu|larksuite)\.(?:cn|com)"
            r"|\b\d+\.\d+\.\d+-\d{12,14}\+git[0-9a-f]+\b"
            r"|\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|\b172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}\b"
            r"|(?:^|[\s\"'`(])/(?:host|Users)/[\w.-]+|/home/(?!vbot\b|runner\b|<)[\w.-]+"
            r"|claude\.ai/code|\bClaude-Session\b"
            r"|\b(?:vita|sz|sh|bj)-\d+(?:-[a-z0-9]+)?\b",
            re.IGNORECASE | re.MULTILINE,
        )
        # Case-sensitive identifier checks leave protocol constants such as ERROR_INTERNAL intact.
        non_distributable_identifier = re.compile(r"\b[a-z][a-z0-9]*(?:[-_][a-z0-9]+)*[-_]internal\b")
        report_terms = re.compile(r"验收|\bacceptance\b", re.IGNORECASE)
        for path in tracked_text_files():
            if path == Path(__file__).resolve():
                continue
            text = path.read_text()
            with self.subTest(file=str(path.relative_to(REPO_ROOT))):
                self.assertNotRegex(text, forbidden)
                self.assertNotRegex(text, non_distributable_identifier)
                if path.suffix == ".md":
                    self.assertNotRegex(text, report_terms)

    def test_no_credentials_are_tracked(self):
        credential_names = re.compile(
            r"(?:^|/)(?:edu_session[^/]*\.json5|[^/]*dictionary[^/]*\.txt|[^/]*\.(?:pem|key)"
            r"|id_(?:rsa|ed25519|ecdsa)(?:\.pub)?|\.env(?:\.[^/]+)?)$"
        )
        credential_values = re.compile(r"(?:\busrpwd\b|\bpassword\b)[\"']?\s*[:=]\s*[\"'][^\"'<$]+[\"']", re.IGNORECASE)
        for path in tracked_files():
            relative = path.relative_to(REPO_ROOT).as_posix()
            with self.subTest(file=relative):
                if relative != ".env.example":
                    self.assertNotRegex(relative, credential_names)
                if path.suffix != ".md" and path in tracked_text_files():
                    self.assertNotRegex(path.read_text(), credential_values)
        ignored = (REPO_ROOT / ".gitignore").read_text().splitlines()
        for pattern in ("edu_session*.json5", "*dictionary*.txt"):
            self.assertIn(pattern, ignored)

    def test_rcp_authoring_examples_and_resource_catalog(self):
        examples, catalogs = [], []
        for suffix in (".md", ".zh-CN.md"):
            guide = (REPO_ROOT / f"docs/guides/rcp-dag{suffix}").read_text()
            blocks = re.findall(r"```json\n(.*?)```", guide, re.S)
            self.assertEqual(len(blocks), 4)
            goals = [json.loads(block) for block in blocks]
            self.assertEqual([g["input_type"] for g in goals],
                             ["DagPresetRef", "DagPresetRef", "DagSpec", "DagSpec"])
            for arg in goals[1]["input"]["template_args"]:
                json.loads(arg["value_json"])
            goal = goals[2]
            self.assertEqual(goal["input_type"], "DagSpec")
            nodes = goal["input"]["nodes"]
            self.assertEqual([n["id"] for n in nodes], ["first", "second"])
            self.assertEqual(nodes[1]["dependencies"], ["first"])
            self.assertTrue(all(n["command_type"] == "SleepCommand" for n in nodes))
            examples.append(goals)
            catalog = (REPO_ROOT / f"docs/guides/rcp-presets{suffix}").read_text()
            presets = re.findall(r"^\| `([^`]+\.json)` \|", catalog, re.M)
            self.assertEqual(len(presets), 94)
            self.assertEqual(len(set(presets)), len(presets))
            self.assertTrue(all(not p.startswith("/") and ".." not in p for p in presets))
            expression_doc = (REPO_ROOT / f"docs/resources/expressions{suffix}").read_text()
            body_doc = (REPO_ROOT / f"docs/resources/body-trajectories{suffix}").read_text()
            emotions = re.findall(r"^\| (\d+) \| `(\d{3}_[^`]+)` \|", expression_doc, re.M)
            self.assertEqual(len(emotions), 116)
            self.assertEqual(len({int(row[0]) for row in emotions}), 116)
            for number, name in emotions:
                self.assertEqual(int(number), int(name[:3]))
            trajectories = re.findall(
                r"^\| `([^`]+\.npz)` \| `(RL_ACTION_POLICY[1-4])` \| ([^|]+) \| ([^|]+) \|$",
                body_doc, re.M,
            )
            self.assertEqual(len(trajectories), 71)
            self.assertEqual(len({row[0] for row in trajectories}), 71)
            body_pairs = []
            for resource, method, description, references in trajectories:
                self.assertNotIn("/", resource)
                self.assertTrue(description.strip())
                referenced_presets = re.findall(r"`([^`]+\.json)`", references)
                self.assertTrue(referenced_presets)
                self.assertTrue(set(referenced_presets).issubset(presets))
                body_pairs.append((resource, method, referenced_presets))
            self.assertIn(
                ("WAVE_50hz.npz", "RL_ACTION_POLICY1", ["actions/WAVE.json"]),
                body_pairs,
            )
            catalogs.append((presets, emotions, body_pairs))
            self.assertIn(f"rcp-presets{suffix}", document_links(guide))
            self.assertIn(f"rcp-dag{suffix}", document_links(catalog))
        self.assertEqual(examples[0], examples[1])
        self.assertEqual(catalogs[0], catalogs[1])

    def test_rcp_command_reference_covers_schema(self):
        schema = (REPO_ROOT / "schemas/aorta/schemas/service/rcp/function_input.fbs").read_text()
        types = re.search(r"union NodeCommand \{(.*?)\}", schema, re.S).group(1)
        names = re.findall(r"\b(\w+Command)\b", types)
        self.assertEqual(len(names), 13)
        for suffix in (".md", ".zh-CN.md"):
            reference = (REPO_ROOT / f"docs/interfaces/rcp-commands{suffix}").read_text()
            for name in names:
                section = reference.split(f"## {name}\n", 1)[1].split("\n## ", 1)[0]
                table = re.search(r"table " + name + r" \{(.*?)\}", schema, re.S).group(1)
                fields = re.findall(r"^\s*(\w+):", table, re.M)
                documented = re.findall(r"^\| `(\w+)` \|", section, re.M)
                self.assertEqual(set(documented), set(fields), name)

    def test_head_trajectory_resources_and_pairings(self):
        variants = []
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"docs/resources/head-trajectories{suffix}").read_text()
            body = (REPO_ROOT / f"docs/resources/body-trajectories{suffix}").read_text()
            presets_doc = (REPO_ROOT / f"docs/guides/rcp-presets{suffix}").read_text()
            body_names = set(re.findall(r"^\| `([^`]+\.npz)` \|", body, re.M))
            presets = set(re.findall(r"^\| `([^`]+\.json)` \|", presets_doc, re.M))
            rows = re.findall(
                r"^\| `([^`]+\.csv)` \| `(STREAM)` \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$",
                page, re.M,
            )
            self.assertEqual(len(rows), 66)
            self.assertEqual(len({row[0] for row in rows}), 66)
            mapped = {}
            for name, method, description, bodies, references in rows:
                self.assertNotIn("/", name)
                self.assertTrue(description.strip())
                linked_bodies = re.findall(r"`([^`]+\.npz)`", bodies)
                linked_presets = re.findall(r"`([^`]+\.json)`", references)
                self.assertTrue(linked_presets)
                self.assertTrue(set(linked_bodies).issubset(body_names))
                self.assertTrue(set(linked_presets).issubset(presets))
                mapped[name] = (method, linked_bodies, linked_presets)
            self.assertEqual(mapped["WAVE.csv"],
                             ("STREAM", ["WAVE_50hz.npz"], ["actions/WAVE.json"]))
            self.assertEqual(mapped["HAPPY_JUMP.csv"][1], ["HAPPY_BOUNCE_50hz.npz"])
            self.assertEqual(mapped["FORTUNE_CAT.csv"][1],
                             ["FORTUNE_CAT_50hz.npz", "FORTUNE_CAT_L_50hz.npz"])
            self.assertIn(f"head-trajectories{suffix}", document_links(body))
            variants.append(mapped)
        self.assertEqual(variants[0], variants[1])

    def test_foxglove_launch_commands_match_translations(self):
        variants = []
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"docs/guides/foxglove{suffix}").read_text()
            scripts = re.findall(r"```bash\n(.*?)```", page, re.S)
            variants.append(scripts)
            for script in scripts:
                result = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            launches = [script for script in scripts if script.startswith("aorta-foxglove-bridge ")]
            self.assertEqual(len(launches), 3)
            published = next(script for script in launches if "--config " in script)
            for required in ("--config /opt/vita/aorta/edu/foxglove_bridge.yaml",
                             "--host 192.168.126.2", "--port 8765"):
                self.assertIn(required, published)
            self.assertNotIn("--include", published)
            launch = next(script for script in launches
                          if "--include " in script and "--host 192.168.126.2" in script)
            topics = re.findall(r"--include ([^\s\\]+)", launch)
            self.assertEqual(len(topics), 44)
            self.assertEqual(len(set(topics)), 44)
            self.assertNotIn("speech/asr_result", topics)
            self.assertNotIn("voice/event", topics)
            self.assertTrue(all(not topic.startswith("/") for topic in topics))
            for required in ("--group default", "--host 192.168.126.2", "--port 8765",
                             "--zenoh-config /opt/vita/aorta/edu/edu_session.json5"):
                self.assertIn(required, launch)
            setup = next(script for script in scripts if script.startswith("whoami\n"))
            self.assertIn("export ZENOH_SESSION_CONFIG_URI=/opt/vita/aorta/edu/edu_session.json5", setup)
            self.assertIn("ws://192.168.126.2:8765", page)
        self.assertEqual(variants[0], variants[1])

    def test_foxglove_wifi_tunnel_addresses_and_offline_commands(self):
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"docs/guides/foxglove{suffix}").read_text()
            scripts = re.findall(r"```bash\n(.*?)```", page, re.S)
            login = next(script for script in scripts if '\nssh "$ROBOT_SSH_TARGET"\n' in script)
            setup = next(script for script in scripts if script.startswith("whoami\n"))
            launch = next(script for script in scripts if "--host 127.0.0.1" in script)
            self.assertLess(scripts.index(login), scripts.index(setup))
            self.assertLess(scripts.index(setup), scripts.index(launch))
            self.assertIn("ROBOT_SSH_TARGET='vbot@<robot-wifi-ip>'", login)
            self.assertEqual(re.findall(r"--include ([^\s\\]+)", launch), ["bms_state", "imu_raw"])
            for required in ("--group default", "--port 8765",
                             "--zenoh-config /opt/vita/aorta/edu/edu_session.json5",
                             "--blacklist-full 'aorta/*/ctx/**'",
                             "--blacklist-full 'aorta/*/sys/telemetry/**'",
                             "--ctx-snapshot-interval-ms 0"):
                self.assertIn(required, launch)
            tunnels = [script for script in scripts if "ssh -N -T " in script]
            self.assertEqual(len(tunnels), 2)
            # Stub SSH: inspect expansion and argument boundaries, never connect.
            stub = '''ROBOT_SSH_TARGET='vbot@<robot-wifi-ip>'
ssh() { printf '%s\\n' "$@"; }
'''
            for script, local_port in zip(tunnels, (8765, 18765)):
                self.assertLess(scripts.index(launch), scripts.index(script))
                result = subprocess.run([shutil.which("bash"), "--noprofile", "--norc", "-c", stub + script],
                                        env={"PATH": "/usr/bin"}, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.splitlines(), [
                    "-N", "-T", "-o", "ExitOnForwardFailure=yes", "-L",
                    f"127.0.0.1:{local_port}:127.0.0.1:8765", "vbot@<robot-wifi-ip>",
                ])
                self.assertIn(f"ws://127.0.0.1:{local_port}", page)
            for value in ("ws://localhost:8765", "aorta/default/pub/bms_state",
                          "aorta/default/pub/imu_raw", "connect failed: Connection refused",
                          "administratively prohibited", "Ctrl+C"):
                self.assertIn(value, page)
            self.assertNotIn("StrictHostKeyChecking=no", page)
            connection = (REPO_ROOT / f"docs/robots/quadruped-common/connection{suffix}").read_text()
            self.assertIn(f"../../guides/foxglove{suffix}", document_links(connection))
            guide_index = (REPO_ROOT / f"docs/guides/README{suffix}").read_text()
            self.assertIn("Wi-Fi", guide_index)
        self.assertNotIn("Do not use the computer's\n`localhost` for a bridge running on the robot.",
                         (REPO_ROOT / "docs/guides/foxglove.md").read_text())
        self.assertNotIn("bridge 在机器人上运行时，不要填写电脑的 `localhost`",
                         (REPO_ROOT / "docs/guides/foxglove.zh-CN.md").read_text())

    def test_mapping_workflow_commands_match_and_use_json(self):
        documents = [(REPO_ROOT / f"docs/guides/mapping-localization{suffix}").read_text()
                     for suffix in (".md", ".zh-CN.md")]
        blocks = [re.findall(r"```bash\n(.*?)```", text, re.DOTALL) for text in documents]
        self.assertEqual(blocks[0], blocks[1])
        self.assertEqual(re.findall(r"`([^`\n]+)`", documents[0]),
                         re.findall(r"`([^`\n]+)`", documents[1]))
        requests = []
        map_list_requests = []
        for block in blocks[0]:
            result = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for line in block.splitlines():
                args = shlex.split(line)
                self.assertEqual(args[0], "timeout")
                self.assertRegex(args[1], r"^[1-9][0-9]*s$")
                self.assertEqual(args[2], "aorta")
                self.assertNotIn("--once", args)
                if args[3:5] == ["service", "call"]:
                    self.assertEqual(args[7:], ["--timeout", "5"])
                    if args[5] == "/slam/set_slam_mode":
                        requests.append(json.loads(args[6]))
                    else:
                        self.assertEqual(args[5], "/slam/map_asset/list")
                        map_list_requests.append(json.loads(args[6]))
        self.assertEqual(requests, [
            {"mode": 1, "map_name": ""},
            {"mode": 2, "map_name": ""},
            {"mode": 2, "map_name": "edu_lab_1f"},
            {"mode": 3, "request_reloc": True, "map_name": "edu_lab_1f"},
            {"mode": 3, "request_reloc": True, "map_name": ""},
        ])
        self.assertEqual(map_list_requests, [{"scope": "LOCAL", "include_artifacts": False}])

    def test_device_environment_shell_examples(self):
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/getting-started/device-environment{suffix}").read_text()
            blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
            for block in blocks:
                result = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            setup = next(block for block in blocks if "# BEGIN VBOT EDU environment" in block)
            # Stub source: validate export order and values without loading device files.
            stub = '''source() {
  VBOT_TEST_SOURCES="${VBOT_TEST_SOURCES:+$VBOT_TEST_SOURCES,}$1"
  export RMW_IMPLEMENTATION=wrong ROS_DOMAIN_ID=wrong ROS_LOCALHOST_ONLY=wrong
}
'''
            observed = '''printf '%s\\n' "$PATH" "$ZENOH_SESSION_CONFIG_URI" "$VBOT_TEST_SOURCES" "$RMW_IMPLEMENTATION" "$ROS_DOMAIN_ID" "$ROS_LOCALHOST_ONLY"'''
            result = subprocess.run([shutil.which("bash"), "--noprofile", "--norc", "-c", stub + setup + observed],
                                    env={"PATH": "/usr/bin"}, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), [
                "/opt/vita/aorta/bin:/usr/bin", "/opt/vita/aorta/edu/edu_session.json5",
                "/opt/vita/ros/humble/setup.bash,/opt/vita/aorta/ros/local_setup.bash",
                "rmw_fastrtps_cpp", "178", "1",
            ])
            live_commands = [line for block in blocks for line in block.splitlines() if line.startswith("timeout ")]
            self.assertTrue(live_commands)
            for line in live_commands:
                self.assertRegex(line, r"^timeout 15s (aorta|ros2) (topic (list|echo)|service list|schema get|interface show)(?: |$)")
                if " topic echo " in line:
                    self.assertTrue("--count 1" in line or "--once" in line)
                if "ros2 topic" in line or "ros2 service" in line:
                    self.assertIn("--no-daemon", line)

    def test_aorta_ros2_reference_identifiers_match_translations(self):
        documents = [(REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}").read_text()
                     for suffix in (".md", ".zh-CN.md")]
        # Fenced commands are compared separately; their delimiters are not inline code.
        prose = [re.sub(r"```.*?```", "", text, flags=re.DOTALL) for text in documents]
        self.assertEqual(re.findall(r"`([^`\n]+)`", prose[0]), re.findall(r"`([^`\n]+)`", prose[1]))
        self.assertEqual(re.findall(r"```bash\n(.*?)```", documents[0], re.DOTALL),
                         re.findall(r"```bash\n(.*?)```", documents[1], re.DOTALL))

    def test_public_topic_inventory_and_safe_discovery_commands(self):
        command_topics = {"/locomotion/joy", "/locomotion/velocity_command", "/light/ear_modulation", "/audio/play_pcm"}
        for suffix, subscribe, publish in ((".md", "subscribe", "publish"), (".zh-CN.md", "订阅", "发布")):
            text = (REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}").read_text()
            rows = [line.split("|")[1:-1] for line in text.splitlines()
                    if line.startswith("|") and "| pub/sub — " in line]
            self.assertEqual(len(rows), 46)
            topics = {row[1].strip(" `") for row in rows}
            self.assertEqual(len(topics), 46)
            for row in rows:
                self.assertEqual(len(row), 6)
                topic = row[1].strip(" `")
                self.assertEqual(row[3].strip(), f"pub/sub — {publish if topic in command_topics else subscribe}")
                self.assertIn("`", row[4])
                self.assertIn("/msg/", row[5])
            self.assertIn("| `/system/sm_status` | `/sm/status` |", text)
            self.assertIn("| `/slam/static_transforms` | `/tf_static` |", text)
            self.assertIn("| `/locomotion/joy` | `/joy` |", text)
            self.assertNotIn("/rcp/execute_task", topics)
            self.assertIn("`aorta_msgs/action/ExecuteTask`", text)
            self.assertNotIn("blocked_dependency", text)
            self.assertNotIn("No native EDU counterpart", text)
            self.assertNotIn("无原生 EDU 对应接口", text)
            for block in re.findall(r"```bash\n(.*?)```", text, re.DOTALL):
                result = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                for line in block.splitlines():
                    self.assertRegex(line, r"^timeout 15s (aorta|ros2) (topic echo|action (list|info)|interface show)(?: |$)")
                    if " topic echo " in line:
                        self.assertTrue("--count 1" in line or "--once" in line)
                        self.assertNotIn(shlex.split(line)[5], command_topics)
                    if "ros2 topic echo /tf_static" in line:
                        self.assertIn("--qos-durability transient_local", line)
                        self.assertIn("--qos-reliability reliable", line)

    def test_public_service_index_matches_schema_routes(self):
        routes = json.loads((REPO_ROOT / "schemas/ros2/routes.json").read_text())["routes"]
        expected = {(route["aorta"]["key"], route["ros"]["name"])
                    for route in routes if route["kind"] == "service"}
        self.assertEqual(len(expected), 36)
        self.assertEqual(len({key for key, _ in expected}), 35)
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}").read_text()
            rows = [line.split("|")[1:-1] for line in page.splitlines()
                    if line.startswith("|") and "| service — " in line]
            self.assertEqual(len(rows), len(expected))
            actual = {(row[0].strip(" `"), row[1].strip(" `")) for row in rows}
            self.assertEqual(actual, expected)
            for key, guide in (("/get_jpeg_images", "cameras"),
                               ("/rcp/function_input", "rcp"),
                               ("/locomotion/control_enable", "locomotion"),
                               ("/system/power_saving/enable", "system-peripherals"),
                               ("/light_node/fill_light", "system-peripherals"),
                               ("/system/power_saving/set_policy", "system-peripherals"),
                               ("/display_node/add_images", "system-peripherals"),
                               ("/display_node/get_images_status", "system-peripherals"),
                               ("/display_node/del_images", "system-peripherals"),
                               ("/function/following", "locomotion")):
                row = next(row for row in rows if row[0].strip(" `") == key)
                links = document_links(row[2])
                self.assertEqual(len(links), 1)
                self.assertEqual(urlsplit(links[0]).path, f"{guide}{suffix}")
                self.assertIn(f"`{key}`", (REPO_ROOT / f"docs/interfaces/{guide}{suffix}").read_text())
            for operation in ("list", "get_metadata", "set_active_map", "remove", "move"):
                key = "/slam/map_asset/" + operation
                row = next(row for row in rows if row[0].strip(" `") == key)
                links = document_links(row[2])
                self.assertEqual(len(links), 1)
                self.assertEqual(urlsplit(links[0]).path, f"../guides/mapping-localization{suffix}")
                guide = REPO_ROOT / f"docs/guides/mapping-localization{suffix}"
                self.assertIn(f"`{key}`", guide.read_text())
            self.assertRegex(page, r"35 (Aorta services|个 Aorta service)")
            self.assertRegex(page, r"36 (ROS 2 service entrances|个 ROS 2 service 入口)")
            self.assertRegex(page, r"46 (distinct Aorta routes|个不同的 Aorta 路由)")
            rcp = (REPO_ROOT / f"docs/interfaces/rcp{suffix}").read_text()
            for identifier in ("function_msgs/srv/FunctionInput",
                               "aorta.services.rcp.FunctionInputRequest",
                               "aorta.services.rcp.FunctionInputResponse", "accepted=true"):
                self.assertIn(f"`{identifier}`", rcp)

    def test_extended_schema_contracts_have_family_field_guidance(self):
        fields = {
            "sensors": ("alarm_full", "p_positive_voltage_mv", "recharge_thresh_percent",
                        "record_counts_start", "record_counts_end", "smart_charge_soc_limit",
                        "smart_charge_enabled", "charge_source", "pd_role", "charge_session_id"),
            "locomotion": ("kind", "phase", "progress_seq", "execution_timeout_ms", "owner",
                           "cmd_smoothing_ratio", "valid_until_ns", "CLEAR_COMMAND_SMOOTHING_OVERRIDE=3",
                           "resources_only", "resources_released", "request_context", "target_req_id",
                           "server_epoch", "motion_lease", "lease_epoch"),
            "system-peripherals": ("custom_images_name", "loop", "brightness", "enable",
                                   "owner", "sequence", "ttl_ms", "effective_brightness",
                                   "peripheral_msgs/srv/PlayEmotion", "peripheral_msgs/srv/DisplayImgs"),
        }
        for suffix in (".md", ".zh-CN.md"):
            for family, identifiers in fields.items():
                page = (REPO_ROOT / f"docs/interfaces/{family}{suffix}").read_text()
                for identifier in identifiers:
                    with self.subTest(language=suffix, family=family, field=identifier):
                        self.assertIn(f"`{identifier}`", page)
            dag = (REPO_ROOT / f"docs/guides/rcp-dag{suffix}").read_text()
            row = next(line for line in dag.splitlines() if line.startswith("| `execution_timeout_ms` |"))
            self.assertRegex(row, r"progress does not extend|进度不能延长")

    def test_display_and_navigation_contracts_follow_current_behavior(self):
        for suffix in (".md", ".zh-CN.md"):
            display = (REPO_ROOT / f"docs/interfaces/system-peripherals{suffix}").read_text()
            for item in ("480×854", "4096", "8 MiB", "32 MiB", "status=SUCCESS", "target_state=0"):
                self.assertIn(item, display)
            for service in ("/display_node/add_images", "/display_node/del_images",
                            "/display_node/get_images_status", "/display_node/play_emotion_native"):
                self.assertIn(f"`{service}`", display)
            for path in ("srv/AddImages.srv", "srv/DelImages.srv", "srv/GetImagesStatus.srv",
                         "srv/PlayEmotion.srv", "msg/ShowImg.msg", "msg/CustomImageSequenceStatus.msg"):
                self.assertIn("../../schemas/ros2/aorta_msgs/" + path, document_links(display))
            self.assertNotRegex(display, r"not the sequence-registration|不提供图片序列注册")
            for field in ("upload_id", "frame_offset", "total_frames", "total_bytes",
                          "next_frame_offset", "complete=true", "has_aorta_header", "status=0"):
                self.assertIn(f"`{field}`", display)
            self.assertIn("rosidl", display)
            commands = (REPO_ROOT / f"docs/interfaces/rcp-commands{suffix}").read_text()
            for item in ("`max_xvel`", "`maxXvel`", "`NAV_TO_POINT`"):
                self.assertIn(item, commands)
            self.assertNotRegex(commands, r"clamps values below 5000|小于 5000 的值提升")
            head = commands.split("## HeadCommand\n", 1)[1].split("\n## ", 1)[0]
            duration = next(line for line in head.splitlines() if line.startswith("| `duration_ms` |"))
            self.assertRegex(duration, r"positive values are forwarded unchanged|正值原样透传")

    def test_every_public_topic_links_to_a_family_usage_guide(self):
        expected = {
            "sensors": 12, "cameras": 10, "perception": 2, "audio": 4,
            "locomotion": 9, "system-peripherals": 4, "rcp": 1, "mapping-localization": 4,
        }
        for suffix in (".md", ".zh-CN.md"):
            source = REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}"
            counts = {}
            for line in source.read_text().splitlines():
                if not line.startswith("|") or "| pub/sub — " not in line:
                    continue
                cells = line.split("|")[1:-1]
                topic = cells[1].strip(" `")
                links = document_links(cells[0])
                self.assertEqual(len(links), 1, topic)
                target = (source.parent / links[0]).resolve()
                name = target.name.removesuffix(suffix)
                counts[name] = counts.get(name, 0) + 1
                self.assertTrue(target.is_file(), target)
                self.assertIn(f"`{topic}`", target.read_text(), f"{topic}: {target}")
            self.assertEqual(counts, expected)

    def test_family_guides_have_matching_identifiers_and_read_only_examples(self):
        for name in ("sensors", "cameras", "locomotion", "system-peripherals", "rcp"):
            documents = [(REPO_ROOT / f"docs/interfaces/{name}{suffix}").read_text()
                         for suffix in (".md", ".zh-CN.md")]
            with self.subTest(family=name):
                prose = [re.sub(r"```.*?```", "", text, flags=re.DOTALL) for text in documents]
                self.assertEqual(re.findall(r"`([^`\n]+)`", prose[0]),
                                 re.findall(r"`([^`\n]+)`", prose[1]))
                blocks = [re.findall(r"```bash\n(.*?)```", text, re.DOTALL) for text in documents]
                self.assertEqual(blocks[0], blocks[1])
                self.assertTrue(blocks[0])
                for block in blocks[0]:
                    result = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    for line in block.splitlines():
                        self.assertRegex(line, r"^timeout 15s (aorta|ros2) (topic (list|echo)|schema get|action (list|info)|interface show)(?: |$)")
                        if " topic echo " in line:
                            self.assertTrue("--count 1" in line or "--once" in line)
                            self.assertNotIn(shlex.split(line)[5], {
                                "/locomotion/joy", "/locomotion/velocity_command", "/light/ear_modulation",
                            })

    def test_camera_native_codec_guidance_and_permission_checks(self):
        blocks = []
        for suffix, language, section in (
            (".md", "en/", "hardware-decoding-on-s100"),
            (".zh-CN.md", "", "s100-硬件解码"),
        ):
            page = (REPO_ROOT / f"docs/interfaces/cameras{suffix}").read_text()
            self.assertIn(
                "https://developer.d-robotics.cc/rdk_s_doc/" + language
                + "Advanced_development/multimedia_development/S100/codec",
                document_links(page),
            )
            self.assertIn("`hb_mm_mc_*`", page)
            checks = re.findall(r"```sh\n(.*?)```", page, re.DOTALL)
            self.assertEqual(len(checks), 1)
            blocks.append(checks[0])
            parsed = subprocess.run(["sh", "-n"], input=checks[0], text=True, capture_output=True)
            self.assertEqual(parsed.returncode, 0, parsed.stderr)
            self.assertIn("id -nG", checks[0])
            self.assertIn("[ -c /dev/vpu ] && [ -r /dev/vpu ] && [ -w /dev/vpu ]", checks[0])
            self.assertNotRegex(checks[0], r"\b(?:sudo|chmod|chown|usermod|dd)\b|>\s*/dev/")
            recipe = (REPO_ROOT / f"recipes/camera/README{suffix}").read_text()
            self.assertIn(f"../../docs/interfaces/cameras{suffix}#{section}", document_links(recipe))
        self.assertEqual(blocks[0], blocks[1])

    def test_s100_camera_build_deployment_examples_match_translations(self):
        commands = []
        for suffix, title, ending in (
            (".md", "## C++: S100 hardware decoding", "## Completion, failures and exit"),
            (".zh-CN.md", "## C++ S100 硬件解码", "## 完成、失败与退出"),
        ):
            page = (REPO_ROOT / f"recipes/camera/README{suffix}").read_text()
            section = page.split(title, 1)[1].split(ending, 1)[0]
            blocks = re.findall(r"```bash\n(.*?)```", section, re.DOTALL)
            self.assertEqual(len(blocks), 3)
            commands.append(blocks)
            for block in blocks:
                parsed = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True)
                self.assertEqual(parsed.returncode, 0, parsed.stderr)
            self.assertIn("bazel build --config=arm64 //recipes/camera:main_cpp_s100_decode", blocks[0])
            self.assertIn('"$AORTA_CPP_SDK_DIR/lib/libaorta_core.so.14"', blocks[1])
            self.assertIn("sha256sum {} + > SHA256SUMS", blocks[1])
            self.assertIn("/usr/hobot/lib", blocks[2])
            self.assertIn("./bin/camera-s100 --camera left --execute --consent --count 5 --timeout 15", blocks[2])
            self.assertNotIn("bazel run", "\n".join(blocks))
            self.assertIn("`frame.vir_ptr[0]`", section)
            self.assertIn("`frame.vir_ptr[1]`", section)
        self.assertEqual(commands[0], commands[1])

    def test_audio_control_contracts_follow_public_schema(self):
        routes = {route["id"]: route for route in json.loads(
            (REPO_ROOT / "schemas/ros2/routes.json").read_text())["routes"]}
        self.assertEqual(routes["audio.play_pcm"]["aorta"]["types"]["message"], "aorta.topic.audio.PcmPlayback")
        self.assertEqual(routes["audio.play_pcm"]["ros"]["type"], "aorta_msgs/msg/PcmPlayback")
        self.assertEqual(routes["speech.speech_control"]["ros"]["type"], "speech_msgs/srv/SpeechControl")
        for suffix in (".md", ".zh-CN.md"):
            audio = (REPO_ROOT / f"docs/interfaces/audio{suffix}").read_text()
            index = (REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}").read_text()
            for name in ("audio.play_pcm", "speech.speech_control"):
                route = routes[name]
                self.assertIn(f'`{route["aorta"]["key"]}`', audio)
                self.assertIn(f'`{route["ros"]["type"]}`', audio)
                self.assertIn(f'`{route["aorta"]["key"]}`', index)
                for field in ("single_writer", "rate_per_second", "burst", "max_request_bytes"):
                    self.assertIn(field, route["command"])
            for field in ("frame_sequence", "sample_rate", "bit_depth", "num_channels", "num_samples", "audio_data"):
                self.assertIn(f'`{field}`', audio)
            examples = [json.loads(block) for block in re.findall(r"```json\n(.*?)```", audio, re.S)]
            self.assertEqual(examples, [{"request_type": 1, "enable": False, "mode": 0}])

    def test_perception_and_audio_contracts_match_translations(self):
        contracts = {
            "perception": (
                ("/perception/detections2d", "perception.Detection2DArray", "vision_msgs/msg/Detection2DArray"),
                ("/perception/poses", "perception.PoseDetection", "vision_msgs/msg/PoseDetection"),
            ),
            "audio": (
                ("/raw_audio_dump", "foxglove.RawAudio", "foxglove_msgs/msg/RawAudio"),
                ("/audio/uwb_adpcm_segment", "foxglove.RawAudio", "foxglove_msgs/msg/RawAudio"),
                ("/uwb/audio_done", "aorta.uwb.AudioDoneEvent", "aorta_msgs/msg/AudioDoneEvent"),
            ),
        }
        for name, routes in contracts.items():
            documents = [(REPO_ROOT / f"docs/interfaces/{name}{suffix}").read_text()
                         for suffix in (".md", ".zh-CN.md")]
            with self.subTest(document=name):
                self.assertEqual(re.findall(r"`([^`\n]+)`", documents[0]),
                                 re.findall(r"`([^`\n]+)`", documents[1]))
                blocks = [re.findall(r"```bash\n(.*?)```", text, re.DOTALL) for text in documents]
                self.assertEqual(blocks[0], blocks[1])
                for text in documents:
                    self.assertIn("pub/sub", text)
                    for topic, aorta_type, ros_type in routes:
                        self.assertIn(f"| `{topic}` | `{aorta_type}` | `{topic}` | `{ros_type}` |", text)
                for block in blocks[0]:
                    result = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    for line in block.splitlines():
                        self.assertRegex(line, r"^timeout 15s (aorta|ros2) (topic (list|echo)|schema get|interface show)(?: |$)")
                        if " topic echo " in line:
                            self.assertTrue("--count 1" in line or "--once" in line)
                        if "ros2 topic" in line:
                            self.assertIn("--no-daemon", line)
                        self.assertNotIn("topic echo /audio/uwb_adpcm_segment", line)
        for suffix in (".md", ".zh-CN.md"):
            index = (REPO_ROOT / f"docs/interfaces/aorta-ros2{suffix}").read_text()
            for routes in contracts.values():
                for topic, _, _ in routes:
                    self.assertIn(f"| `{topic}` | `{topic}` | pub/sub", index)

    def test_removed_voice_outputs_are_not_advertised(self):
        paths = [*REPO_ROOT.glob("AGENTS*.md"), *REPO_ROOT.glob("schemas/README*.md")]
        for directory in ("docs", "recipes", "skills", "catalog"):
            paths.extend((REPO_ROOT / directory).rglob("*.md"))
        paths.extend(REPO_ROOT / path for path in ("recipes/audio/main.py", "recipes/audio/main.cc"))
        for path in paths:
            text = path.read_text()
            for retired in ("/speech/asr_result", "/voice/event", "--source asr", "--provider tag"):
                self.assertNotIn(retired, text, str(path))
        for suffix, sources in ((".md", ("robot-body microphone", "UWB signalling")),
                                (".zh-CN.md", ("本体麦克风", "UWB 信令"))):
            text = (REPO_ROOT / f"docs/interfaces/audio{suffix}").read_text()
            for source in sources:
                self.assertIn(source, text)
            self.assertIn("`/raw_audio_dump`", text)
            self.assertIn("`/audio/uwb_adpcm_segment`", text)

    def test_device_entry_orders_login_before_shell_setup(self):
        for suffix in (".md", ".zh-CN.md"):
            guide = (REPO_ROOT / f"docs/robots/foot_quadruped/README{suffix}").read_text()
            links = document_links(guide)
            login = f"../quadruped-common/connection{suffix}"
            setup = f"../../getting-started/device-environment{suffix}"
            self.assertLess(links.index(login), links.index(setup))

    def test_agent_content_api_routes(self):
        expected = [
            "GET /api/skills", "GET /api/skills/{name}",
            "PUT /api/skills/{name}", "DELETE /api/skills/{name}",
            "GET /api/agents-md", "PUT /api/agents-md",
        ]
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/interfaces/agent/content-api{suffix}").read_text()
            routes = re.findall(r"^\| `((?:GET|PUT|DELETE) /api/[^`]+)` \|", text, re.MULTILINE)
            self.assertEqual(routes, expected)
            self.assertIn('target:"user"', text)
            self.assertNotIn('target:"project"', text)
            self.assertNotIn("DELETE /api/agents-md", text)

    def test_agent_content_api_documented_requests(self):
        expected = [
            ("--get", "/skills"), ("--get", "/skills/campus-guide"),
            ("-X PUT", "/skills/campus-guide"), ("--get", "/skills/campus-guide"),
            ("--get", "/agents-md"), ("-X PUT", "/agents-md"),
            ("--get", "/agents-md"), ("-X DELETE", "/skills/campus-guide?target=user"),
        ]
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/interfaces/agent/content-api{suffix}").read_text()
            blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
            self.assertEqual(len(blocks), 6)
            commands = "\n".join(blocks)
            self.assertEqual(
                re.findall(r'vbot_curl (--get|-X PUT|-X DELETE) "\$VBOT_API_URL/api([^\"]+)"', commands),
                expected,
            )
            self.assertIn('--rawfile content ./campus-guide/SKILL.md', commands)
            self.assertIn('--rawfile content ./device-AGENTS.md', commands)
            self.assertIn('select(.path == "/userdata/.vbot/content/user/skills/campus-guide/SKILL.md")', commands)
            self.assertIn('select(.path == "/userdata/.vbot/content/user/AGENTS.md")', commands)
            self.assertIn('[[ "${CONFIRM_SKILL_DELETE:-}" == campus-guide ]]', blocks[-1])

    def test_agent_content_api_shell_syntax(self):
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/interfaces/agent/content-api{suffix}").read_text()
            for index, block in enumerate(re.findall(r"```bash\n(.*?)```", text, re.DOTALL)):
                with self.subTest(language=suffix, block=index):
                    result = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_agent_mcp_configuration_routes(self):
        expected = [
            "GET /servers", "POST /servers", "GET /servers/{name}/config",
            "PUT /servers/{name}/config", "PATCH /servers/{name}", "DELETE /servers/{name}",
            "POST /servers/refresh",
        ]
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/interfaces/agent/mcp-config{suffix}").read_text()
            routes = re.findall(r"^\| `((?:GET|POST|PUT|PATCH|DELETE) /[^`]+)` \|", text, re.MULTILINE)
            self.assertEqual(routes, expected)
            self.assertIn("/api/admin/extensions/vbot-mcp/http", text)
            self.assertNotIn("no server-definition DELETE", text)
            self.assertNotIn("目前没有删除服务定义", text)
            for field in ("canAddServers", "canEdit", "canDelete", "catalogReady", "refreshPending",
                          "configError", "diagnostics", "toolCount", "revision", "headerNames",
                          "envHttpHeaders", "hasBearerToken", "storageAvailable", "loadError"):
                self.assertIn(field, text)

    def test_agent_mcp_configuration_request_shapes(self):
        expected = [
            ("--get", "/servers"), ("-X POST", "/servers?workingDir=$VBOT_WORKING_DIR"),
            ("-X POST", "/servers/refresh?workingDir=$VBOT_WORKING_DIR"),
            ("--get", "/servers"), ("--get", "/servers/edu-tools/config"),
            ("-X PUT", "/servers/edu-tools/config?workingDir=$VBOT_WORKING_DIR"),
            ("-X PATCH", "/servers/edu-tools?workingDir=$VBOT_WORKING_DIR"),
            ("--get", "/servers"),
            ("-X DELETE", "/servers/edu-tools?workingDir=$VBOT_WORKING_DIR"),
            ("--get", "/servers"),
        ]
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/interfaces/agent/mcp-config{suffix}").read_text()
            create, edit = [json.loads(example) for example in
                            re.findall(r"```json\n(.*?)```", text, re.DOTALL)]
            self.assertEqual(create, {"name": "edu-tools", "type": "http",
                                      "url": "http://192.168.127.2:18081/mcp", "headers": {}})
            self.assertEqual(set(edit), {"revision", "url", "headers", "envHttpHeaders"})
            self.assertEqual(edit["url"], create["url"])
            blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
            self.assertEqual(len(blocks), 6)
            commands = "\n".join(blocks)
            self.assertEqual(re.findall(
                r'vbot_mcp_curl (--get|-X POST|-X PUT|-X PATCH|-X DELETE) "\$VBOT_MCP_API_URL([^\"]+)"',
                commands), expected)
            bodies = [json.loads(body) for body in re.findall(r"--data-binary '([^']+)'", commands)]
            self.assertEqual(bodies, [create, {"enabled": False}])
            self.assertIn("--max-time 35", commands)
            self.assertNotIn("--retry", commands)
            delete = blocks[-1]
            for guard in ('[[ "${CONFIRM_MCP_DELETE:-}" == edu-tools ]]',
                          '.source == "global" and .canDelete == true'):
                self.assertIn(guard, delete)
                self.assertLess(delete.index(guard), delete.index("-X DELETE"))

    def test_agent_mcp_endpoint_is_explicit_not_a_default_connection(self):
        for suffix in (".md", ".zh-CN.md"):
            guide = (REPO_ROOT / f"docs/guides/agent-integration{suffix}").read_text()
            blocks = re.findall(r"```bash\n(.*?)```", guide, re.DOTALL)
            self.assertEqual(len(blocks), 1)
            assignment = next(line for line in blocks[0].splitlines() if line.startswith("MCP_URL="))
            result = subprocess.run(
                ["bash", "-c", "unset MCP_URL\n" + assignment],
                text=True, capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Set MCP_URL to your registered MCP service URL", result.stderr)
            for page in ("docs/interfaces/agent/README", "docs/interfaces/agent/http-mcp",
                         "docs/guides/agent-integration"):
                content = (REPO_ROOT / f"{page}{suffix}").read_text()
                self.assertNotRegex(content, r"[Dd]efault S100 endpoint|默认 S100 (?:入口|MCP)")

    def test_agent_mcp_configuration_code_is_bilingual_and_parseable(self):
        english = (REPO_ROOT / "docs/interfaces/agent/mcp-config.md").read_text()
        chinese = (REPO_ROOT / "docs/interfaces/agent/mcp-config.zh-CN.md").read_text()
        for language in ("bash", "json"):
            pattern = rf"```{language}\n(.*?)```"
            blocks = re.findall(pattern, english, re.DOTALL)
            self.assertEqual(blocks, re.findall(pattern, chinese, re.DOTALL))
            if language == "bash":
                for block in blocks:
                    result = subprocess.run(["bash", "-n"], input=block, text=True, capture_output=True)
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_agent_mcp_configuration_is_discoverable(self):
        for suffix in (".md", ".zh-CN.md"):
            for page, target in (
                ("AGENTS", f"docs/interfaces/agent/mcp-config{suffix}"),
                ("docs/interfaces/README", f"agent/mcp-config{suffix}"),
                ("docs/interfaces/agent/README", f"mcp-config{suffix}"),
                ("docs/interfaces/agent/http-mcp", f"mcp-config{suffix}"),
                ("docs/guides/agent-integration", f"../interfaces/agent/mcp-config{suffix}"),
            ):
                with self.subTest(page=page, suffix=suffix):
                    self.assertIn(target, document_links((REPO_ROOT / f"{page}{suffix}").read_text()))

    def test_agent_mcp_json_examples(self):
        for suffix in (".md", ".zh-CN.md"):
            path = REPO_ROOT / f"docs/interfaces/agent/http-mcp{suffix}"
            examples = re.findall(r"```json\n(.*?)```", path.read_text(), re.DOTALL)
            self.assertEqual(len(examples), 3)
            definition, request, response = [json.loads(example) for example in examples]
            self.assertEqual(definition["name"], "edu_add")
            self.assertEqual(request["params"]["name"], definition["name"])
            self.assertEqual(request["method"], "tools/call")
            self.assertEqual(request["id"], response["id"])
            self.assertFalse(response["result"]["isError"])
            self.assertEqual(json.loads(response["result"]["content"][0]["text"])["value"], 3)

    def test_agent_mcp_documented_sequence(self):
        for suffix in (".md", ".zh-CN.md"):
            path = REPO_ROOT / f"docs/guides/agent-integration{suffix}"
            examples = re.findall(r"```bash\n(.*?)```", path.read_text(), re.DOTALL)
            self.assertEqual(len(examples), 1)
            requests = [json.loads(body) for body in re.findall(r"-d '([^']+)'", examples[0])]
            self.assertEqual(
                [request["method"] for request in requests],
                ["initialize", "notifications/initialized", "tools/list", "tools/call", "tools/call"],
            )
            self.assertEqual(requests[0]["params"]["protocolVersion"], "2025-06-18")
            self.assertNotIn("id", requests[1])
            self.assertEqual([request["params"]["name"] for request in requests[3:]], ["edu_echo", "edu_add"])

    def test_robot_type_documentation_entries(self):
        robot_types = ("foot_quadruped", "wheel_quadruped", "foot_humanoid")
        for suffix in (".md", ".zh-CN.md"):
            index = REPO_ROOT / f"docs/robots/README{suffix}"
            index_links = document_links(index.read_text())
            for robot_type in robot_types:
                with self.subTest(robot_type=robot_type, language=suffix):
                    guide_link = f"{robot_type}/README{suffix}"
                    self.assertIn(guide_link, index_links)
                    self.assertIn(f"`{robot_type}`", (index.parent / guide_link).read_text())

    def test_robot_dog_shared_connection_guide(self):
        for suffix in (".md", ".zh-CN.md"):
            with self.subTest(language=suffix):
                guide = REPO_ROOT / f"docs/robots/quadruped-common/connection{suffix}"
                text = guide.read_text()
                images = re.findall(r'''<img\b[^>]*\bsrc=["']([^"']+)["']''', text)
                self.assertEqual(images, ["assets/wired-connection.png"])
                self.assertIn(images[0], document_links(text))
                self.assertTrue((guide.parent / images[0]).is_file())
                for label in ("USB-C", "Ethernet Adapter", "Ethernet Port", "Developer Computer"):
                    self.assertIn(f"**{label}**", text)
                for value in (
                    "`foot_quadruped`", "`wheel_quadruped`", "`192.168.126.100`", "`192.168.126.2`",
                    "`255.255.255.0`", "`192.168.126.0/24`",
                ):
                    self.assertIn(value, text)
                blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
                self.assertEqual(len(blocks), 9)
                self.assertEqual(blocks[0].strip(),
                                 'ROBOT_WIFI_IP=REPLACE_WITH_DEVICE_IP\nssh "vbot@$ROBOT_WIFI_IP"')
                self.assertEqual(
                    [block.strip() for block in blocks[1:5]],
                    ["ssh vbot@192.168.126.2", "whoami", "passwd", "exit"],
                )
                for page, link in (
                    ("docs/robots/foot_quadruped/README", f"../quadruped-common/connection{suffix}"),
                    ("docs/robots/wheel_quadruped/README", f"../quadruped-common/connection{suffix}"),
                    ("docs/robots/README", f"quadruped-common/connection{suffix}"),
                    ("docs/getting-started/README", f"../robots/quadruped-common/connection{suffix}"),
                    ("docs/development/README", f"../robots/quadruped-common/connection{suffix}"),
                ):
                    self.assertIn(link, document_links((REPO_ROOT / f"{page}{suffix}").read_text()))
                for robot_type in ("foot_quadruped", "wheel_quadruped"):
                    self.assertIn(f"../{robot_type}/README{suffix}", document_links(text))
                    self.assertFalse((REPO_ROOT / f"docs/robots/{robot_type}/connection{suffix}").exists())

    def test_robot_dog_wireless_connection_workflow(self):
        for suffix, start, end, markers in (
            (".md", "## Wireless connection through the mobile app",
             "## 3. Verify the first SSH login", ("Vbot App", "already be bound", "Settings → About", 'ssh "vbot@$ROBOT_WIFI_IP"')),
            (".zh-CN.md", "## 通过手机 App 无线连接",
             "## 3. 验证首次 SSH 登录", ("Vbot App", "已经绑定当前设备", "设置 → 关于", 'ssh "vbot@$ROBOT_WIFI_IP"')),
        ):
            page = (REPO_ROOT / f"docs/robots/quadruped-common/connection{suffix}").read_text()
            wireless = page.split(start, 1)[1].split(end, 1)[0]
            positions = [wireless.index(marker) for marker in markers]
            self.assertEqual(positions, sorted(positions))
            self.assertIn("ROBOT_WIFI_IP=REPLACE_WITH_DEVICE_IP", wireless)
            self.assertIn("192.168.126.2", wireless)
            for path in ("docs/robots/quadruped-common/connection", "docs/getting-started/README",
                         "docs/robots/foot_quadruped/README", "docs/robots/wheel_quadruped/README"):
                document = (REPO_ROOT / f"{path}{suffix}").read_text()
                self.assertIn("Vbot App", document)
                self.assertIn("Settings → About" if suffix == ".md" else "设置 → 关于", document)
                self.assertNotRegex(document, r"DHCP|administration page|client list|router IP lookup"
                                             r"|(?:in|reported by) the router|路由器管理|路由器.*(?:查询|列表|显示)")
            for path in ("README", "docs/getting-started/README",
                         "docs/getting-started/device-environment",
                         "docs/robots/README", "docs/robots/foot_quadruped/README",
                         "docs/robots/wheel_quadruped/README"):
                self.assertIn("Wi-Fi", (REPO_ROOT / f"{path}{suffix}").read_text())

    def test_public_key_setup_commands(self):
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/robots/quadruped-common/connection{suffix}").read_text()
            blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
            for block in blocks:
                result = subprocess.run(["bash", "-n"], input=block, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            # Parse only: never generate a key, access an agent or install anything.
            commands = [shlex.split(block.replace("\\\n", "")) for block in blocks]
            self.assertEqual([args for args in commands if args[0] == "ssh-keygen"], [[
                "ssh-keygen", "-t", "ed25519", "-f", "~/.ssh/id_ed25519", "-C", "vbot-dev",
            ]])
            self.assertEqual([args for args in commands if args[0] == "ssh-add"], [[
                "ssh-add", "~/.ssh/id_ed25519",
            ]])
            self.assertEqual([args for args in commands if args[0] == "ssh-copy-id"], [[
                "ssh-copy-id", "-i", "~/.ssh/id_ed25519.pub", "vbot@192.168.126.2",
            ]])

    def test_public_key_login_check_disables_password_fallback(self):
        # Only shell builtins run. Never contact a robot or read the real private key.
        bash = shutil.which("bash")
        self.assertIsNotNone(bash)
        stub = '''timeout() {
  printf '%s\\n' "$1"
  shift
  "$@"
}
ssh() {
  printf '%s\\n' "$@"
  return "$VBOT_TEST_SSH_STATUS"
}
'''
        expected_options = [
            "-o", "BatchMode=yes", "-o", "PreferredAuthentications=publickey",
            "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
            "-o", "ControlPath=none", "-o", "ConnectTimeout=5", "-o", "ConnectionAttempts=1",
            "vbot@192.168.126.2", "whoami",
        ]
        for suffix in (".md", ".zh-CN.md"):
            text = (REPO_ROOT / f"docs/robots/quadruped-common/connection{suffix}").read_text()
            blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
            probes = [block for block in blocks if "BatchMode=yes" in block]
            self.assertEqual(len(probes), 1)
            for status in (0, 255):
                with self.subTest(language=suffix, status=status):
                    result = subprocess.run(
                        [bash, "--noprofile", "--norc", "-c", stub + probes[0]],
                        env={"PATH": "", "VBOT_TEST_SSH_STATUS": str(status)},
                        capture_output=True, text=True, timeout=5,
                    )
                    self.assertEqual(result.returncode, status, result.stderr)
                    arguments = result.stdout.splitlines()
                    self.assertEqual(arguments[:2], ["10s", "-i"])
                    self.assertTrue(arguments[2].endswith("/.ssh/id_ed25519"))
                    self.assertEqual(arguments[3:], expected_options)

    def test_robot_dog_guides_share_sensor_specification(self):
        for suffix in (".md", ".zh-CN.md"):
            specification = REPO_ROOT / f"docs/hardware/quadruped-common/sensors{suffix}"
            self.assertTrue(specification.is_file())
            sensor_index = REPO_ROOT / f"docs/hardware/sensors{suffix}"
            self.assertIn(f"quadruped-common/sensors{suffix}", document_links(sensor_index.read_text()))
            for robot_type in ("foot_quadruped", "wheel_quadruped"):
                with self.subTest(robot_type=robot_type, language=suffix):
                    guide = REPO_ROOT / f"docs/robots/{robot_type}/README{suffix}"
                    self.assertIn(
                        f"../../hardware/quadruped-common/sensors{suffix}",
                        document_links(guide.read_text()),
                    )
            # The bipedal guide must not direct developers to robot-dog parameters.
            bipedal = REPO_ROOT / f"docs/robots/foot_humanoid/README{suffix}"
            self.assertFalse(any("quadruped-common/" in link for link in document_links(bipedal.read_text())))

    def test_sensor_specification_numeric_parity(self):
        english = (REPO_ROOT / "docs/hardware/quadruped-common/sensors.md").read_text()
        chinese = (REPO_ROOT / "docs/hardware/quadruped-common/sensors.zh-CN.md").read_text()
        # Keep signs, decimal values, and ordering aligned between translations.
        pattern = r"(?<![A-Za-z0-9])[-+]?\d+(?:\.\d+)?"
        self.assertEqual(
            re.findall(pattern, english.replace("−", "-")),
            re.findall(pattern, chinese.replace("−", "-")),
        )

    def test_bilingual_document_pairs(self):
        for path in markdown_files():
            with self.subTest(file=str(path.relative_to(REPO_ROOT))):
                self.assertTrue(translation_path(path).is_file(), "Missing translation")
                body = re.sub(r"\A---\n.*?\n---\n", "", path.read_text(), count=1, flags=re.DOTALL).lstrip()
                self.assertIn(language_navigation(path), body.splitlines()[:5])

    def test_translated_code_examples_match(self):
        for path in markdown_files():
            if path.name.endswith(".zh-CN.md"):
                continue
            with self.subTest(file=str(path.relative_to(REPO_ROOT))):
                counterpart = translation_path(path)
                self.assertTrue(counterpart.is_file(), "Missing translation")
                self.assertEqual(
                    re.findall(r"```[^\n]*\n(.*?)```", path.read_text(), re.DOTALL),
                    re.findall(r"```[^\n]*\n(.*?)```", counterpart.read_text(), re.DOTALL),
                    "Keep commands and executable examples identical in both languages",
                )

    def test_document_links_keep_selected_language(self):
        for path in markdown_files():
            body = path.read_text().replace(language_navigation(path), "")
            for destination in document_links(body):
                target = urlsplit(destination.strip("<>"))
                if target.scheme or target.netloc or not target.path.endswith(".md"):
                    continue
                with self.subTest(file=str(path.relative_to(REPO_ROOT)), link=destination):
                    self.assertEqual(
                        path.name.endswith(".zh-CN.md"),
                        target.path.endswith(".zh-CN.md"),
                        "Document links must retain the selected language",
                    )

    def test_homepage_uses_root_readme(self):
        self.assertTrue((REPO_ROOT / "README.md").is_file())
        # GitHub prefers a .github README over the repository-root README.
        higher_priority_readmes = [
            path.name for path in (REPO_ROOT / ".github").iterdir()
            if path.is_file() and (
                path.name.casefold() == "readme"
                or path.name.casefold().startswith("readme.")
            )
        ]
        self.assertEqual(higher_priority_readmes, [], "Keep the homepage README at the repository root")

    def test_required_files(self):
        for relative in REQUIRED_FILES:
            with self.subTest(path=relative):
                self.assertTrue((REPO_ROOT / relative).is_file(), relative)

    def test_markdown_links(self):
        for path in markdown_files():
            relative = path.relative_to(REPO_ROOT)
            for destination in document_links(path.read_text()):
                target = urlsplit(destination.strip("<>"))
                if target.scheme or target.netloc or not target.path:
                    continue
                with self.subTest(file=str(relative), link=destination):
                    self.assertTrue((path.parent / unquote(target.path)).exists())

    def test_python_and_cpp_sdk_layout(self):
        package_dirs = sorted(path.name for path in (REPO_ROOT / "packages").iterdir() if path.is_dir())
        self.assertEqual(package_dirs, ["aorta"])
        language_dirs = sorted(path.name for path in (REPO_ROOT / "packages/aorta").iterdir() if path.is_dir())
        self.assertEqual(language_dirs, ["cpp", "python"])
        for language in language_dirs:
            for suffix in (".md", ".zh-CN.md"):
                self.assertTrue((REPO_ROOT / f"packages/aorta/{language}/README{suffix}").is_file())

    def test_cpp_recipe_sources_and_explicit_targets(self):
        for recipe in ("device-info", "subscribe-state", "service-call", "camera", "audio", "locomotion", "rcp-task"):
            directory = REPO_ROOT / "recipes" / recipe
            self.assertTrue((directory / "main.cc").is_file())
            build = (directory / "BUILD.bazel").read_text()
            self.assertIn('name = "main_cpp"', build)
            self.assertIn('tags = ["manual"]', build)
            for suffix in (".md", ".zh-CN.md"):
                links = document_links((directory / f"README{suffix}").read_text())
                self.assertIn("main.cc", links)
                self.assertIn(f"../../packages/aorta/cpp/README{suffix}", links)

    def test_development_area_navigation(self):
        areas = ("docs", "packages", "catalog", "recipes", "blueprints", "skills")
        for suffix in (".md", ".zh-CN.md"):
            homepage = (REPO_ROOT / f"README{suffix}").read_text()
            self.assertEqual(homepage.splitlines()[0], "# VBOT Lab")
            guide_links = document_links((REPO_ROOT / f"docs/README{suffix}").read_text())
            for folder in areas:
                with self.subTest(language=suffix, area=folder):
                    self.assertIn(f"{folder}/README{suffix}", document_links(homepage))
                    if folder != "docs":
                        self.assertIn(f"../{folder}/README{suffix}", guide_links)
            packages = (REPO_ROOT / f"packages/README{suffix}").read_text()
            self.assertIn(f"aorta/python/README{suffix}", document_links(packages))
            self.assertIn("Aorta Python SDK", packages)

    def test_python_sdk_installation_uses_release_wheels(self):
        install_scripts = []
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"packages/aorta/python/README{suffix}").read_text()
            setup = page.split("## 3.", 1)[0]
            scripts = re.findall(r"```bash\n(.*?)```", setup, re.S)
            self.assertEqual(len(scripts), 1)
            script = scripts[0]
            install_scripts.append(script)
            result = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("python -m pip install", script)
            self.assertIn("python -m pip install --no-index", script)
            self.assertNotIn('"flatbuffers==25.12.19"', script)
            self.assertIn("flatbuffers-25.12.19-py2.py3-none-any.whl", script)
            self.assertIn("python -m pip check", script)
            for package in ("aorta_sdk-2026.11.17", "aorta_msgs-2026.11.17",
                            "vbot_edu_msgs-2026.12.12", "flatbuffers-25.12.19"):
                self.assertIn(f"artifacts/edu-sdk-2026.12.12/{package}", script)
            self.assertIn("PyPI", setup)
            self.assertIn(f"../../../docs/development/python-deployment{suffix}", document_links(setup))
            for obsolete in ("A release attaches four wheels", "每个 Release 附带四个 wheel"):
                self.assertNotIn(obsolete, setup)
        self.assertEqual(install_scripts[0], install_scripts[1])

    def test_python_deployment_has_explicit_transfer_and_device_runtime(self):
        blocks = []
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"docs/development/python-deployment{suffix}").read_text()
            scripts = re.findall(r"```bash\n(.*?)```", page, re.S)
            self.assertEqual(len(scripts), 4)
            blocks.append(scripts)
            for script in scripts:
                result = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            for required in ("tools/package_python.py", "PACKAGE_MANIFEST.json", "recipes/common.py", "recipes/observe.py", "scp",
                             "mktemp -d /userdata/vbot/apps/", "sha256sum -c SHA256SUMS",
                             "python3 -m venv .venv", "--no-index --find-links wheelhouse",
                             "python -m recipes.subscribe-state.main --execute"):
                self.assertIn(required, page)
            self.assertNotIn("pip download", scripts[0])
            self.assertIn("tools/package_python.py --verify", scripts[0])
            self.assertIn("--assets-dir artifacts/edu-sdk-2026.12.12", scripts[0])
            for recipe in (REPO_ROOT / "recipes").glob(f"*/README{suffix}"):
                body = recipe.read_text()
                self.assertIn(f"../../docs/development/python-deployment{suffix}", document_links(body))
                self.assertNotIn("device checkout root", body)
                self.assertNotIn("设备仓库根目录", body)
        self.assertEqual(blocks[0], blocks[1])

    def test_quickstart_checks_out_current_source_ref_and_reuses_container(self):
        config = json.loads((REPO_ROOT / "catalog/release.json").read_text())
        source_ref = config["workspace"]["branch"]
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"docs/getting-started/README{suffix}").read_text()
            compatibility = (REPO_ROOT / f"docs/compatibility{suffix}").read_text()
            scripts = re.findall(r"```bash\n(.*?)```", page, re.S)
            self.assertEqual(scripts[0].strip().splitlines(), [
                "git clone https://github.com/VitaDynamics/vbot-lab.git &&",
                "cd vbot-lab &&",
                f"git checkout {source_ref}",
            ])
            self.assertIn("`git fetch origin`", page)
            self.assertIn("git branch --show-current", page)
            self.assertNotIn("git fetch origin tag", page)
            self.assertNotIn("detached HEAD", page)
            self.assertIn("git switch -c my-edu-app", page)
            self.assertNotIn("git clone --branch", page)
            self.assertNotIn("--single-branch", page)
            for script in scripts:
                result = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(source_ref, page)
            self.assertIn(f"../../docker/README{suffix}", document_links(page))
            self.assertIn("--profile container", page)
            self.assertNotIn("docker compose -f docker/compose.yaml pull", page)
            self.assertNotIn("run --rm dev", page)
            self.assertIn(source_ref, compatibility)
            self.assertNotIn("tag `V1.6.0`", compatibility)
            cpp = (REPO_ROOT / f"packages/aorta/cpp/README{suffix}").read_text()
            self.assertIn("g++ -dumpmachine", cpp)

    def test_cpp_device_deployment_uses_binaries_not_bazel(self):
        blocks = []
        for suffix in (".md", ".zh-CN.md"):
            page = (REPO_ROOT / f"packages/aorta/cpp/README{suffix}").read_text()
            scripts = re.findall(r"```bash\n(.*?)```", page, re.S)
            blocks.append(scripts)
            for script in scripts:
                result = subprocess.run(["bash", "-n"], input=script, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            for required in ("scp -r", "mktemp -d /userdata/vbot/apps/",
                             "sha256sum -c SHA256SUMS", "ldd ./bin/subscribe-state",
                             "./bin/subscribe-state --execute", "libaorta_core.so.14",
                             'cp -L "bazel-bin/recipes/$RECIPE/main_cpp"'):
                self.assertIn(required, page)
            self.assertNotIn("equipped ARM64 device", page)
            self.assertNotIn("如果 ARM64 设备具备构建环境", page)
            for recipe in (REPO_ROOT / "recipes").glob(f"*/README{suffix}"):
                body = recipe.read_text()
                self.assertNotIn("device equipped with Bazel", body)
                self.assertNotIn("具备 Bazel 的 ARM64 设备", body)
                self.assertNotRegex(body, r"bazel run [^\n]*:main_cpp[^\n]*--execute")
                self.assertIn(f"./bin/{recipe.parent.name}", body)
        self.assertEqual(blocks[0], blocks[1])

    def test_recipe_task_index(self):
        lessons = ("sensors", "camera", "perception", "audio", "locomotion", "system-peripherals", "rcp-task", "slam")
        for suffix in (".md", ".zh-CN.md"):
            index = (REPO_ROOT / f"recipes/README{suffix}").read_text()
            links = document_links(index)
            positions = []
            for lesson in lessons:
                link = f"{lesson}/README{suffix}"
                self.assertIn(link, links)
                positions.append(links.index(link))
                page = (REPO_ROOT / "recipes" / link).read_text()
                self.assertIn(f"../README{suffix}", document_links(page))
            self.assertEqual(positions, sorted(positions))
            self.assertIn(f"../packages/README{suffix}", links)
            self.assertIn(f"../blueprints/README{suffix}", links)

    def test_no_legacy_delivery_paths(self):
        for directory in ("sdk", "examples", "tutorials"):
            self.assertFalse((REPO_ROOT / directory).exists())
        for path in markdown_files():
            for destination in document_links(path.read_text()):
                target = urlsplit(destination.strip("<>"))
                if target.scheme or target.netloc:
                    continue
                parts = Path(unquote(target.path)).parts
                with self.subTest(file=str(path.relative_to(REPO_ROOT)), link=destination):
                    self.assertNotIn("sdk", parts)
                    self.assertNotIn("examples", parts)
                    self.assertNotIn("tutorials", parts)

    def test_devcontainer_configuration(self):
        path = REPO_ROOT / ".devcontainer/devcontainer.json"
        config = json.loads(path.read_text())
        self.assertEqual(config["service"], "dev")
        self.assertEqual(config["workspaceFolder"], "/workspace")
        self.assertTrue((path.parent / config["dockerComposeFile"]).is_file())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=REPO_ROOT)
    args = parser.parse_args()
    # Keep runfiles paths lexical: individual files can point outside the tree.
    REPO_ROOT = args.root.absolute()
    unittest.main(argv=[__file__], verbosity=2)
