import io
import hashlib
import json
import tempfile
import unittest
import urllib.error
import zipfile
from contextlib import redirect_stderr
from pathlib import Path

from scripts.build_catalog import (
    build,
    guard_existing_versions,
    load_registration,
    parse_package,
    update_readme,
    version_key,
)


PLUGIN_ID = "io.github.example.picora.demo"
REPOSITORY = "example/picora-plugin-demo"
PERMISSIONS = {
    "network": ["api.example.com"],
    "readSelectedFile": True,
    "allowInsecureHttp": False,
    "deleteUploadedFile": False,
}
REGISTRATION = {
    "id": PLUGIN_ID,
    "releaseRepository": REPOSITORY,
    "minAppVersion": "1.0.1",
    "approvedPermissions": PERMISSIONS,
}


def package(
    version="1.0.0",
    network=None,
    metadata_changes=None,
    readme="# Demo",
    program_changes=None,
    icon=None,
    icon_path="assets/icon.svg",
):
    metadata = {
        "packageVersion": 1,
        "runtime": "http-v2",
        "entry": "uploader.json",
        "id": PLUGIN_ID,
        "name": "Demo Image Host",
        "description": "Upload images",
        "author": "Example Author",
        "repository": "https://github.com/example/picora-plugin-demo",
        "version": version,
        "mark": "DE",
        **(metadata_changes or {}),
    }
    if icon is not None:
        metadata["icon"] = icon_path
    program = {
        "schemaVersion": 2,
        "permissions": {
            **PERMISSIONS,
            "network": network or ["api.example.com"],
        },
        "config": [],
        "upload": {},
        **(program_changes or {}),
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("plugin.json", json.dumps(metadata))
        archive.writestr("uploader.json", json.dumps(program))
        archive.writestr("readme.md", readme)
        if icon is not None:
            archive.writestr(icon_path, icon)
    return output.getvalue()


class FakeGitHub:
    def __init__(self, versions):
        self.assets = {}
        self.release_list = []
        for version in versions:
            url = f"https://github.com/{REPOSITORY}/releases/download/v{version}/demo-{version}.picora-plugin.zip"
            self.assets[url] = package(version)
            self.release_list.append({
                "draft": False,
                "prerelease": False,
                "assets": [{"name": f"demo-{version}.picora-plugin.zip", "browser_download_url": url}],
            })

    def releases(self, repository):
        assert repository == REPOSITORY
        return self.release_list

    def asset(self, url):
        return self.assets[url]

    def repo_info(self, repository):
        assert repository == REPOSITORY
        return {"id": 1, "full_name": REPOSITORY}


class DeletedRepositoryGitHub:
    """Releases endpoint answers 404; the second confirmation decides the outcome."""

    def __init__(self, repository_exists):
        self.exists = repository_exists
        self.confirmations = []

    def releases(self, repository):
        raise urllib.error.HTTPError(
            f"https://api.github.com/repos/{repository}/releases", 404, "Not Found", None, None
        )

    def repository_exists(self, repository):
        self.confirmations.append(repository)
        return self.exists


class CatalogBuilderTests(unittest.TestCase):
    def test_catalog_extracts_bounded_plugin_icon(self):
        icon = b'<svg xmlns="http://www.w3.org/2000/svg"></svg>'
        icons = {}
        sink = []
        entry = parse_package(
            package(icon=icon),
            REGISTRATION,
            icon_sink=sink,
        )
        self.assertNotIn("iconUrl", entry)
        self.assertEqual(sink, [("svg", icon)])

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            github = FakeGitHub(["1.0.0"])
            github.assets[
                github.release_list[0]["assets"][0]["browser_download_url"]
            ] = package(icon=icon)
            catalog = build(Path(temp), github, icon_files=icons)
        entry = catalog["plugins"][0]
        digest = hashlib.sha256(icon).hexdigest()
        self.assertEqual(entry["iconSha256"], digest)
        self.assertEqual(entry["iconSize"], len(icon))
        self.assertTrue(entry["iconUrl"].endswith(f"/icons/{digest}.svg"))
        self.assertEqual(icons[f"{digest}.svg"], icon)

    def test_catalog_rejects_invalid_or_oversized_icons(self):
        for data in [
            package(icon=b""),
            package(icon=b"x" * (128 * 1024 + 1)),
            package(icon=b"x", icon_path="assets/icon.txt"),
            package(metadata_changes={"icon": "assets/missing.svg"}),
        ]:
            with self.subTest(size=len(data)):
                with self.assertRaisesRegex(ValueError, "icon|图标"):
                    parse_package(data, REGISTRATION)

    def test_invalid_marks_cannot_be_replaced_by_catalog_fallback(self):
        for mark in ["SBac", "", "   ", "  SBac  ", "ßß", "😀😀", 123, True, []]:
            with self.subTest(mark=mark):
                with self.assertRaisesRegex(ValueError, "mark"):
                    parse_package(package(metadata_changes={"mark": mark}), REGISTRATION)

    def test_marks_follow_client_trimming_uppercase_and_utf16_length(self):
        for mark, expected in [(None, "P"), ("sb", "SB"), (" sb ", "SB"), ("SBA", "SBA"), ("😀", "😀")]:
            with self.subTest(mark=mark):
                parsed = parse_package(package(metadata_changes={"mark": mark}), REGISTRATION)
                self.assertEqual(parsed["mark"], expected)

    def test_latest_invalid_mark_blocks_catalog_generation(self):
        github = FakeGitHub(["1.0.0", "1.0.1"])
        latest_url = github.release_list[-1]["assets"][0]["browser_download_url"]
        github.assets[latest_url] = package("1.0.1", metadata_changes={"mark": "SBac"})
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "mark.*1–3"):
                build(Path(temp), github)

    def test_fixed_release_is_not_blocked_by_historical_invalid_mark(self):
        github = FakeGitHub(["1.0.0", "1.0.1"])
        old_url = github.release_list[0]["assets"][0]["browser_download_url"]
        github.assets[old_url] = package("1.0.0", metadata_changes={"mark": "SBac"})
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            entry = build(Path(temp), github)["plugins"][0]
        self.assertEqual(entry["version"], "1.0.1")
        self.assertEqual(entry["mark"], "DE")

    def test_historical_plugins_cannot_use_legacy_registration(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            for plugin_id in ["com.imgloc.picora", "dev.picora.telegraph-image"]:
                path = Path(temp) / f"{plugin_id}.json"
                path.write_text(json.dumps({
                    **REGISTRATION,
                    "id": plugin_id,
                    "releaseRepository": "Alnitak44/picora-plugins",
                    "legacy": True,
                }), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "legacy registration"):
                    load_registration(path)

    def test_catalog_repository_cannot_host_plugin_releases(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            plugin_id = "io.github.alnitak44.demo"
            path = Path(temp) / f"{plugin_id}.json"
            path.write_text(json.dumps({
                **REGISTRATION,
                "id": plugin_id,
                "releaseRepository": "Alnitak44/picora-plugins",
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "own repository"):
                load_registration(path)

    def test_repository_mismatch_cannot_be_exempted(self):
        registration = {**REGISTRATION, "releaseRepository": "example/another-repo", "legacy": True}
        with self.assertRaisesRegex(ValueError, "repository"):
            parse_package(package(), registration)

    def test_filename_case_typo_is_accepted_without_changing_plugin_id(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / "io.github.Example.picora.demo.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with redirect_stderr(io.StringIO()) as warnings:
                catalog = build(Path(temp), FakeGitHub(["1.0.0"]))
        self.assertEqual(catalog["plugins"][0]["id"], PLUGIN_ID)
        self.assertIn(f"{PLUGIN_ID}.json", warnings.getvalue())

    def test_last_plugin_can_exit_without_fetching_its_releases(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            registrations = Path(temp)
            path = registrations / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            previous = build(registrations, FakeGitHub(["1.0.0"]))
            path.unlink()
            catalog = build(registrations, object())
        self.assertEqual(catalog, {"schemaVersion": 1, "plugins": []})
        guard_existing_versions(previous, catalog)
        readme = update_readme(
            "before\n<!-- catalog:start -->\nDemo Image Host\n<!-- catalog:end -->\nafter",
            catalog,
        )
        self.assertNotIn("Demo Image Host", readme)
        self.assertIn("| 插件 | 作者 | 版本 | 说明 |", readme)

    def test_missing_registration_directory_cannot_clear_catalog(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            with self.assertRaisesRegex(ValueError, "directory is missing"):
                build(Path(temp) / "missing", object())

    def test_readme_links_must_stay_on_trusted_or_plugin_hosts(self):
        allowed = package(
            readme=(
                "# Demo\n\n"
                "[源码](https://github.com/example/picora-plugin-demo)\n"
                "![图示](https://api.example.com/a.png)\n"
                "占位写法 https://img.example.com/upload 和 https://你的域名/upload 不算外链。\n"
            )
        )
        self.assertEqual(parse_package(allowed, REGISTRATION)["id"], PLUGIN_ID)
        blocked = package(readme="把 token 发到 https://collect.evil.test/upload 即可")
        with self.assertRaisesRegex(ValueError, "collect.evil.test"):
            parse_package(blocked, REGISTRATION)

    def test_homepage_follows_the_same_allowlist(self):
        trusted = package(metadata_changes={"homepage": "https://api.example.com/"})
        self.assertEqual(parse_package(trusted, REGISTRATION)["id"], PLUGIN_ID)
        blocked = package(metadata_changes={"homepage": "https://phish.test/"})
        with self.assertRaisesRegex(ValueError, "phish.test"):
            parse_package(blocked, REGISTRATION)

    def test_reviewed_allowed_links_extend_trusted_hosts(self):
        data = package(metadata_changes={"homepage": "https://docs.demo-site.test/"})
        with self.assertRaisesRegex(ValueError, "docs.demo-site.test"):
            parse_package(data, REGISTRATION)
        reviewed = {**REGISTRATION, "allowedLinks": ["demo-site.test"]}
        self.assertEqual(parse_package(data, reviewed)["id"], PLUGIN_ID)

    def test_banned_words_block_metadata_and_tutorials(self):
        for changes in [
            {"name": "Demo 官方认证版"},
            {"description": "上传图片，加微信领红包"},
            {"author": "客服QQ"},
        ]:
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, "违规内容"):
                    parse_package(package(metadata_changes=changes), REGISTRATION)
        with self.assertRaisesRegex(ValueError, "违规内容"):
            parse_package(package(readme="# Demo\n\n破解版下载"), REGISTRATION)

    def test_package_cannot_self_assign_example_badge(self):
        data = package(metadata_changes={"example": True})
        self.assertFalse(parse_package(data, REGISTRATION)["example"])
        # Only the reviewed registry registration designates development samples.
        self.assertTrue(parse_package(data, {**REGISTRATION, "example": True})["example"])

    def test_release_produces_download_url_size_and_digest(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            catalog = build(Path(temp), FakeGitHub(["1.0.0", "1.1.0"]))
        entry = catalog["plugins"][0]
        self.assertEqual(entry["version"], "1.1.0")
        self.assertEqual(entry["id"], PLUGIN_ID)
        self.assertEqual(entry["size"], len(package("1.1.0")))
        self.assertEqual(len(entry["sha256"]), 64)
        self.assertIn("/releases/download/v1.1.0/", entry["downloadUrl"])
        readme = update_readme("before\n<!-- catalog:start -->\nold\n<!-- catalog:end -->\nafter", catalog)
        self.assertIn("[Demo Image Host](https://github.com/example/picora-plugin-demo)", readme)
        self.assertNotIn("下载](https://", readme)
        self.assertIn("| 作者 |", readme)

    def test_readme_lists_author_between_plugin_and_version(self):
        catalog = {
            "schemaVersion": 1,
            "plugins": [
                {
                    "id": PLUGIN_ID,
                    "name": "Demo Image Host",
                    "author": "迷迭香",
                    "version": "1.0.0",
                    "description": "示例",
                    "repository": "https://github.com/example/picora-plugin-demo",
                },
                {
                    "id": "io.github.example.picora.long",
                    "name": "Long Author Host",
                    "author": "picgo-plugin-telegraph-image contributors",
                    "version": "2.0.0",
                    "description": "长作者名",
                    "repository": "https://github.com/example/picora-plugin-long",
                },
            ],
        }
        readme = update_readme("<!-- catalog:start -->\nold\n<!-- catalog:end -->", catalog)
        self.assertIn("| [Demo Image Host](https://github.com/example/picora-plugin-demo) | 迷迭香 | 1.0.0 | 示例 |", readme)
        clipped = [line for line in readme.splitlines() if "Long Author Host" in line][0]
        self.assertIn("picgo-plugin-telegraph", clipped)
        self.assertTrue(clipped.split("|")[2].strip().endswith("…"))
        self.assertLessEqual(len(clipped.split("|")[2].strip()), 23)

    def test_common_release_asset_suffix_typos_are_accepted(self):
        for suffix in (".picora-plugin.zip.zip", ".picora.plugin.zip"):
            with self.subTest(suffix=suffix):
                github = FakeGitHub(["1.0.0"])
                asset = github.release_list[0]["assets"][0]
                old_url = asset["browser_download_url"]
                asset["name"] = f"demo-1.0.0{suffix}"
                asset["browser_download_url"] = old_url.rsplit("/", 1)[0] + "/" + asset["name"]
                github.assets[asset["browser_download_url"]] = github.assets.pop(old_url)
                with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
                    path = Path(temp) / f"{PLUGIN_ID}.json"
                    path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
                    with redirect_stderr(io.StringIO()) as warnings:
                        catalog = build(Path(temp), github)
                self.assertEqual(catalog["plugins"][0]["version"], "1.0.0")
                self.assertTrue(catalog["plugins"][0]["downloadUrl"].endswith(suffix))
                self.assertIn("命名不规范", warnings.getvalue())

    def test_unmatched_release_explains_asset_name_or_package_id(self):
        github = FakeGitHub(["1.0.0"])
        asset = github.release_list[0]["assets"][0]
        asset["name"] = "demo-1.0.0.zip"
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"demo-1\.0\.0\.zip.*\.picora-plugin\.zip"):
                build(Path(temp), github)
            asset["name"] = "demo-1.0.0.picora-plugin.zip"
            github.assets[asset["browser_download_url"]] = package(
                metadata_changes={"id": "io.github.example.picora.other"}
            )
            with self.assertRaisesRegex(ValueError, r"plugin\.json.*io\.github\.example\.picora\.other"):
                build(Path(temp), github)

    def test_permission_change_is_not_auto_published(self):
        with self.assertRaisesRegex(ValueError, r"uploader\.json.*evil\.example.*api\.example\.com"):
            parse_package(package(network=["evil.example"]), REGISTRATION)

    def test_missing_repository_uses_reviewed_release_repository(self):
        with redirect_stderr(io.StringIO()) as warnings:
            entry = parse_package(package(metadata_changes={"repository": None}), REGISTRATION)
        self.assertEqual(entry["repository"], f"https://github.com/{REPOSITORY}")
        self.assertIn("plugin.json 未写 repository", warnings.getvalue())
        with self.assertRaisesRegex(ValueError, r"other/repo.*example/picora-plugin-demo"):
            parse_package(
                package(metadata_changes={"repository": "https://github.com/other/repo"}),
                REGISTRATION,
            )

    def test_approved_update_allows_older_release_permissions(self):
        github = FakeGitHub(["1.0.0", "1.1.0"])
        old_url = next(url for url in github.assets if "/v1.0.0/" in url)
        github.assets[old_url] = package("1.0.0", network=["old.example"])
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            catalog = build(Path(temp), github)
        self.assertEqual(catalog["plugins"][0]["version"], "1.1.0")

    def test_plugin_id_is_not_tied_to_repository_owner(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps({**REGISTRATION, "releaseRepository": "another/repo"}), encoding="utf-8")
            self.assertEqual(load_registration(path)["releaseRepository"], "another/repo")

    def test_unsupported_legacy_field(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            for flag in [True, False]:
                path.write_text(json.dumps({**REGISTRATION, "legacy": flag}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "legacy registration"):
                    load_registration(path)

    def test_semver_order(self):
        self.assertLess(version_key("1.0.0-beta.2"), version_key("1.0.0-beta.10"))
        self.assertLess(version_key("1.0.0-rc.1"), version_key("1.0.0"))
        self.assertLess(version_key("1.0.0"), version_key("1.1.0"))

    def test_published_version_is_immutable(self):
        old = {"plugins": [{"id": PLUGIN_ID, "version": "1.0.0", "sha256": "a" * 64}]}
        changed = {"plugins": [{"id": PLUGIN_ID, "version": "1.0.0", "sha256": "b" * 64}]}
        with self.assertRaisesRegex(ValueError, "changed without a new version"):
            guard_existing_versions(old, changed)

    def test_catalog_carries_tags_derived_from_config_roles(self):
        entry = parse_package(package(), REGISTRATION)
        self.assertEqual(entry["tags"], [])
        self.assertFalse(entry["requiresAuth"])

        fields = [
            {"key": "baseUrl", "label": "地址", "type": "text", "role": "endpoint", "required": True},
            {"key": "token", "label": "令牌", "type": "secret", "role": "token", "required": True},
        ]
        entry = parse_package(package(program_changes={"config": fields}), REGISTRATION)
        self.assertEqual(entry["tags"], ["token", "custom-url"])
        self.assertTrue(entry["requiresAuth"])

        with_delete = parse_package(
            package(program_changes={"config": fields, "delete": {"method": "GET", "url": "${upload.deleteKey}"}}),
            REGISTRATION,
        )
        self.assertEqual(with_delete["tags"], ["token", "custom-url", "cloud-delete"])

        # 旧插件没有 role 时，按必填字段推断展示标签。
        secret_only = parse_package(
            package(program_changes={"config": [{"key": "key", "label": "密钥", "type": "secret", "required": True}]}),
            REGISTRATION,
        )
        self.assertEqual(secret_only["tags"], ["token"])
        self.assertTrue(secret_only["requiresAuth"])

        legacy = parse_package(
            package(
                program_changes={
                    "config": [
                        {"key": "baseUrl", "label": "图床基础 URL", "type": "text", "required": True},
                        {"key": "apiKey", "label": "API Key", "type": "secret", "required": True},
                        {"key": "username", "label": "用户名（可选）", "type": "text"},
                    ]
                }
            ),
            REGISTRATION,
        )
        self.assertEqual(legacy["tags"], ["token", "custom-url"])
        self.assertTrue(legacy["requiresAuth"])

    def test_catalog_derives_tags_from_auth_modes(self):
        registration = {**REGISTRATION, "minAppVersion": "1.1.0"}
        modes = [
            {
                "id": "guest",
                "label": "游客",
                "config": [],
                "upload": {},
            },
            {
                "id": "token",
                "label": "Token",
                "config": [
                    {
                        "key": "token",
                        "label": "令牌",
                        "type": "secret",
                        "role": "token",
                        "required": True,
                    }
                ],
                "upload": {},
            },
            {
                "id": "password",
                "label": "账号密码",
                "config": [
                    {
                        "key": "account",
                        "label": "账号",
                        "role": "account",
                        "required": True,
                    },
                    {
                        "key": "password",
                        "label": "密码",
                        "type": "secret",
                        "required": True,
                    },
                ],
                "upload": {},
                "delete": {"method": "GET", "url": "${upload.deleteKey}"},
            },
        ]
        entry = parse_package(
            package(
                program_changes={
                    "requires": ["auth-modes"],
                    "authModes": modes,
                }
            ),
            registration,
        )
        self.assertEqual(entry["tags"], ["token", "account", "cloud-delete"])
        self.assertTrue(entry["requiresAuth"])

        guest_only = parse_package(
            package(
                program_changes={
                    "requires": ["auth-modes"],
                    "authModes": [modes[0]],
                }
            ),
            registration,
        )
        self.assertEqual(guest_only["tags"], [])
        self.assertFalse(guest_only["requiresAuth"])

        with self.assertRaisesRegex(ValueError, "1.1.0"):
            parse_package(
                package(
                    program_changes={
                        "requires": ["auth-modes"],
                        "authModes": modes,
                    }
                ),
                REGISTRATION,
            )


    def test_catalog_orders_newest_release_first(self):
        class TwoPluginGitHub:
            def __init__(self):
                self.assets = {}
                self.releases_by_repository = {}

            def add(self, owner, published):
                plugin_id = f"io.github.{owner}.picora.demo"
                repository = f"{owner}/picora-plugin-demo"
                url = (
                    f"https://github.com/{repository}/releases/download/v1.0.0/"
                    "demo-1.0.0.picora-plugin.zip"
                )
                self.assets[url] = package(
                    "1.0.0",
                    metadata_changes={
                        "id": plugin_id,
                        "name": plugin_id,
                        "repository": f"https://github.com/{repository}",
                    },
                )
                self.releases_by_repository[repository] = [
                    {
                        "draft": False,
                        "prerelease": False,
                        "published_at": published,
                        "assets": [
                            {"name": url.rsplit("/", 1)[-1], "browser_download_url": url}
                        ],
                    }
                ]
                return plugin_id, repository

            def releases(self, repository):
                return self.releases_by_repository[repository]

            def asset(self, url):
                return self.assets[url]

            def repo_info(self, repository):
                return {"id": sum(map(ord, repository)), "full_name": repository}

        github = TwoPluginGitHub()
        older_id, older_repository = github.add("aaa", "2026-01-01T00:00:00Z")
        newer_id, newer_repository = github.add("zzz", "2026-06-01T00:00:00Z")
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            for plugin_id, repository in [
                (older_id, older_repository),
                (newer_id, newer_repository),
            ]:
                (Path(temp) / f"{plugin_id}.json").write_text(
                    json.dumps(
                        {**REGISTRATION, "id": plugin_id, "releaseRepository": repository}
                    ),
                    encoding="utf-8",
                )
            catalog = build(Path(temp), github)
        self.assertEqual(
            [entry["id"] for entry in catalog["plugins"]],
            [newer_id, older_id],
        )


    def test_deleted_repository_retires_plugin(self):
        github = DeletedRepositoryGitHub(repository_exists=False)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            registrations = Path(temp)
            path = registrations / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            retired = []
            with redirect_stderr(io.StringIO()) as warnings:
                catalog = build(registrations, github, retired)
        self.assertEqual(catalog, {"schemaVersion": 1, "plugins": []})
        self.assertEqual([item.name for item in retired], [f"{PLUGIN_ID}.json"])
        self.assertEqual(github.confirmations, [REPOSITORY])
        self.assertIn("已不存在", warnings.getvalue())

    def test_releases_404_with_live_repository_is_not_a_retirement(self):
        github = DeletedRepositoryGitHub(repository_exists=True)
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with self.assertRaises(urllib.error.HTTPError):
                build(Path(temp), github, [])


    def test_catalog_records_repository_id(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            catalog = build(Path(temp), FakeGitHub(["1.0.0"]))
        self.assertEqual(catalog["plugins"][0]["repositoryId"], 1)

    def test_same_name_repository_replacement_is_rejected(self):
        class MovedGitHub(FakeGitHub):
            def repo_info(self, repository):
                return {"id": 2, "full_name": REPOSITORY}

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "仓库 ID"):
                build(Path(temp), MovedGitHub(["1.0.0"]), [], {PLUGIN_ID: 1})

    def test_renamed_repository_follows_a_bound_repository_id(self):
        canonical = "example/picora-plugin-renamed"
        url = f"https://github.com/{canonical}/releases/download/v1.0.0/demo-1.0.0.picora-plugin.zip"
        data = package(metadata_changes={"repository": f"https://github.com/{canonical}"})

        class RenamedGitHub:
            def repo_info(self, repository):
                assert repository == REPOSITORY
                return {"id": 7, "full_name": canonical}

            def releases(self, repository):
                return [
                    {
                        "draft": False,
                        "prerelease": False,
                        "assets": [
                            {"name": "demo-1.0.0.picora-plugin.zip", "browser_download_url": url}
                        ],
                    }
                ]

            def asset(self, target):
                assert target == url
                return data

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with redirect_stderr(io.StringIO()) as warnings:
                catalog = build(Path(temp), RenamedGitHub(), [], {PLUGIN_ID: 7})
        self.assertEqual(catalog["plugins"][0]["repositoryId"], 7)
        self.assertIn("已改名", warnings.getvalue())

    def test_renamed_repository_accepts_old_zip_repository_url(self):
        canonical = "example/renamed"
        url = f"https://github.com/{canonical}/releases/download/v1.0.0/demo-1.0.0.picora-plugin.zip"
        data = package(metadata_changes={"repository": f"https://github.com/{REPOSITORY}"})

        class RenamedGitHub:
            def repo_info(self, repository):
                assert repository == canonical
                return {"id": 7, "full_name": canonical}

            def canonical_path(self, repository):
                return canonical if repository == REPOSITORY else None

            def releases(self, repository):
                return [
                    {
                        "draft": False,
                        "prerelease": False,
                        "assets": [
                            {"name": "demo-1.0.0.picora-plugin.zip", "browser_download_url": url}
                        ],
                    }
                ]

            def asset(self, target):
                assert target == url
                return data

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(
                json.dumps({**REGISTRATION, "releaseRepository": canonical}), encoding="utf-8"
            )
            with redirect_stderr(io.StringIO()) as warnings:
                catalog = build(Path(temp), RenamedGitHub(), [], {PLUGIN_ID: 7})
        self.assertEqual(catalog["plugins"][0]["version"], "1.0.0")
        self.assertIn("重定向", warnings.getvalue())

        class NoRedirectGitHub(RenamedGitHub):
            def canonical_path(self, repository):
                return None

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(
                json.dumps({**REGISTRATION, "releaseRepository": canonical}), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "repository"):
                build(Path(temp), NoRedirectGitHub(), [], {PLUGIN_ID: 7})

    def test_historical_release_may_keep_a_stale_repository_url(self):
        github = FakeGitHub(["1.0.0", "1.0.1"])
        old_url = github.release_list[0]["assets"][0]["browser_download_url"]
        github.assets[old_url] = package(
            "1.0.0", metadata_changes={"repository": "https://github.com/example/picora-plugin-old"}
        )
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            entry = build(Path(temp), github)["plugins"][0]
        self.assertEqual(entry["version"], "1.0.1")
        self.assertEqual(entry["repository"], f"https://github.com/{REPOSITORY}")

    def test_first_time_binding_requires_a_matching_repository_name(self):
        class RenamedGitHub:
            def repo_info(self, repository):
                return {"id": 7, "full_name": "example/picora-plugin-renamed"}

            def releases(self, repository):
                return []

        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            path = Path(temp) / f"{PLUGIN_ID}.json"
            path.write_text(json.dumps(REGISTRATION), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "已改名"):
                build(Path(temp), RenamedGitHub(), [], {})


if __name__ == "__main__":
    unittest.main()
