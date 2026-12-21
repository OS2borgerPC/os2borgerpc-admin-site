from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings

from system.models import (
    AssociatedScript,
    AssociatedScriptParameter,
    Batch,
    BatchParameter,
    Input,
    Job,
    Product,
    Script,
    ScriptTag,
)
from system.script_fetcher import Parameter, Script as FetchedScript, fetch_scripts
from system.tests_security import make_group, make_pc, make_site


class FetchScriptsTests(SimpleTestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.clone = Path(self.directory.name) / "commit"
        self.clone.mkdir()
        self.repo_name = patch(
            "system.script_fetcher.get_repo_name", return_value=self.directory.name
        )
        self.repo_name.start()
        self.addCleanup(self.repo_name.stop)
        git_patch = patch("system.script_fetcher.subprocess.run")
        self.git = git_patch.start()
        self.addCleanup(git_patch.stop)

    def test_requires_descriptions_directory(self):
        with self.assertRaisesMessage(CommandError, "only os2borgerpc-core-scripts 2.x"):
            fetch_scripts("https://example.com/scripts.git", "commit")

    def test_only_reads_descriptions_and_resolves_source_from_repo_root(self):
        descriptions = self.clone / "descriptions"
        descriptions.mkdir()
        (self.clone / "scripts").mkdir()
        (self.clone / "scripts" / "test.sh").write_text("echo test")
        description = (
            "---\ntitle: Test\nversion: 1\nparent: Example\n"
            "source: scripts/test.sh\nuid: test\nparameters: []\n---\nDescription"
        )
        (descriptions / "test.md").write_text(description)
        (self.clone / "outside.md").write_text(
            description.replace("uid: test", "uid: outside")
        )

        scripts = fetch_scripts("https://example.com/scripts.git", "commit")

        self.assertEqual([script.uid for script in scripts], ["test"])
        self.assertEqual(scripts[0].sourcePath, str(self.clone / "scripts" / "test.sh"))
        self.git.assert_called_once_with(
            ["git", "-C", str(self.clone), "checkout", "commit"], check=True
        )


class InstallCoreScriptsTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        settings = override_settings(MEDIA_ROOT=self.directory.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.source = Path(self.directory.name) / "new.sh"
        self.source.write_bytes(b"new executable")
        self.parameters = [Parameter("Updated input", "STRING", "new default", True)]
        self.fetched = FetchedScript(
            title="Example",
            version="2",
            parent="Core",
            sourcePath=str(self.source),
            compatible_versions=None,
            compatible_images=[],
            description="New description",
            tag="Core",
            partners=None,
            hidden=True,
            security=False,
            uid="example",
            parameters=self.parameters,
        )
        self.site = make_site("import-site")

    def install(self, scripts=None):
        stdout, stderr = StringIO(), StringIO()
        with patch(
            "system.management.commands.fetch_and_install_core_scripts.fetch_scripts",
            return_value=[self.fetched] if scripts is None else scripts,
        ):
            call_command(
                "fetch_and_install_core_scripts",
                commitHash="commit",
                stdout=stdout,
                stderr=stderr,
            )
        return stderr.getvalue()

    def create_script(self, uid="example", name="Example (version: 1)", site=None):
        script = Script.objects.create(
            uid=uid, name=name, site=site, description="Old description"
        )
        script.executable_code.save("old.sh", ContentFile(b"old executable"))
        return script

    def create_input(self, script, position=0, value_type="STRING"):
        return Input.objects.create(
            script=script,
            name="Old input",
            value_type=value_type,
            position=position,
            mandatory=False,
            default_value="old default",
        )

    def test_uid_update_preserves_script_inputs_and_existing_relations(self):
        script = self.create_script()
        inp = self.create_input(script)
        group = make_group("import-group", self.site)
        association = AssociatedScript.objects.create(
            group=group, script=script, position=0
        )
        policy_value = AssociatedScriptParameter.objects.create(
            associated_script=association, input=inp, string_value="policy value"
        )
        batch = Batch.objects.create(script=script, site=self.site, name="batch")
        batch_value = BatchParameter.objects.create(
            batch=batch, input=inp, string_value="job value"
        )
        pc = make_pc("import-pc", self.site)
        job = Job.objects.create(batch=batch, pc=pc)
        old_tag = ScriptTag.objects.create(name="Old tag")
        script.tags.add(old_tag)
        product = Product.objects.create(name="Product")
        script.products.add(product)
        old_path = script.executable_code.name

        self.assertEqual(self.install(), "")

        script.refresh_from_db()
        inp.refresh_from_db()
        self.assertEqual(script.name, "Example (version: 2)")
        self.assertEqual(script.description, "New description")
        self.assertTrue(script.is_hidden)
        self.assertNotEqual(script.executable_code.name, old_path)
        with script.executable_code.open("rb") as executable:
            self.assertEqual(executable.read(), b"new executable")
        self.assertEqual(
            (inp.name, inp.mandatory, inp.default_value),
            ("Updated input", True, "new default"),
        )
        policy_value.refresh_from_db()
        batch_value.refresh_from_db()
        self.assertEqual(policy_value.string_value, "policy value")
        self.assertEqual(batch_value.string_value, "job value")
        self.assertTrue(
            AssociatedScript.objects.filter(pk=association.pk, script=script).exists()
        )
        self.assertTrue(Job.objects.filter(pk=job.pk, batch=batch).exists())
        self.assertTrue(script.tags.filter(pk=old_tag.pk).exists())
        self.assertTrue(script.tags.filter(name="Core").exists())
        self.assertTrue(script.products.filter(pk=product.pk).exists())

        new_path = script.executable_code.name
        self.install()
        script.refresh_from_db()
        self.assertEqual(script.executable_code.name, new_path)
        self.assertEqual(list(script.inputs.values_list("id", flat=True)), [inp.pk])

    def test_name_and_version_match_adopts_uid_in_place(self):
        script = self.create_script(uid=None, name="Example (version: 2)")
        inp = self.create_input(script)
        self.install()
        script.refresh_from_db()
        inp.refresh_from_db()
        self.assertEqual(script.uid, "example")
        self.assertEqual(inp.name, "Updated input")
        self.assertEqual(Script.objects.count(), 1)

    def test_existing_name_with_another_uid_does_not_prevent_creation(self):
        original = self.create_script(uid="other", name="Example (version: 2)")
        self.install()
        created = Script.objects.get(uid="example")
        self.assertNotEqual(original.pk, created.pk)
        self.assertEqual(created.name, original.name)
        self.assertEqual(created.inputs.get().name, "Updated input")

    def test_missing_uid_and_local_uid_are_skipped(self):
        local = self.create_script(site=self.site)
        missing = FetchedScript(**{**vars(self.fetched), "uid": None})
        errors = self.install([missing, self.fetched])
        self.assertIn("missing UID", errors)
        self.assertIn("local script", errors)
        local.refresh_from_db()
        self.assertEqual(local.description, "Old description")
        self.assertEqual(Script.objects.count(), 1)

    def test_incompatible_inputs_are_skipped_for_uid_and_name_matches(self):
        for uid in ("example", None):
            for mode in ("extra", "missing", "type", "position"):
                with self.subTest(uid=uid, mode=mode):
                    script = self.create_script(uid=uid, name="Example (version: 2)")
                    if mode != "missing":
                        self.create_input(
                            script,
                            position=1 if mode == "position" else 0,
                            value_type="INT" if mode == "type" else "STRING",
                        )
                    if mode == "extra":
                        self.create_input(script, position=1)
                    original_path = script.executable_code.name
                    errors = self.install()
                    self.assertIn("incompatible parameters", errors)
                    script.refresh_from_db()
                    self.assertEqual(script.uid, uid)
                    self.assertEqual(script.description, "Old description")
                    self.assertEqual(script.executable_code.name, original_path)
                    script.delete()

    def test_failure_rolls_back_changes_and_removes_new_file(self):
        script = self.create_script()
        inp = self.create_input(script)
        old_path = script.executable_code.name
        with patch.object(Input, "save", side_effect=RuntimeError("input save failed")):
            with self.assertRaisesMessage(RuntimeError, "input save failed"):
                self.install()
        script.refresh_from_db()
        inp.refresh_from_db()
        self.assertEqual(script.name, "Example (version: 1)")
        self.assertEqual(script.executable_code.name, old_path)
        self.assertEqual(inp.name, "Old input")
        self.assertEqual(
            sorted(p.name for p in (Path(self.directory.name) / "script_uploads").iterdir()),
            [Path(old_path).name],
        )
