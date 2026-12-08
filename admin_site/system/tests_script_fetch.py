from pathlib import Path
from tempfile import TemporaryDirectory
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from system.management.commands.fetch_and_install_core_scripts import Command
from system.models import (
    AssociatedScript,
    AssociatedScriptParameter,
    Batch,
    Configuration,
    Country,
    Customer,
    Input,
    PCGroup,
    Script,
    SecurityProblem,
    Site,
)
from system.script_fetcher import (
    Parameter,
    Script as FetchedScript,
    parse_md_to_script,
)


class ScriptFetchUidTest(TestCase):
    @patch(
        "system.management.commands.fetch_and_install_core_scripts."
        "fetch_scripts"
    )
    def test_dry_run_does_not_write_database(self, fetch_scripts):
        """
        Verify that --dry-run reports a proposed script without writing rows.

        The test replaces repository fetching with one in-memory Script object.
        It verifies the command reports the generated UID and leave/creates
        counts, while Script and Input row totals remain unchanged.
        """
        fetched_script = FetchedScript(
            title="Dry run test",
            version="1",
            parent="System",
            sourcePath="/tmp/dry-run-test.sh",
            sourceFilename="dry-run-test.sh",
            compatible_versions=None,
            compatible_images=[],
            description="Dry run description",
            tag="System",
            partners=None,
            hidden=False,
            security=False,
            uid="abc123:dry-run-test.sh",
            parameters=[
                Parameter(
                    name="Enabled",
                    type="BOOLEAN",
                    default="false",
                    mandatory=True,
                )
            ],
        )
        fetch_scripts.return_value = [fetched_script]
        script_count = Script.objects.count()
        input_count = Input.objects.count()
        output = StringIO()

        call_command(
            "fetch_and_install_core_scripts",
            commitHash="abc123",
            dry_run=True,
            stdout=output,
        )

        rendered = output.getvalue()
        self.assertIn("WOULD CREATE:", rendered)
        self.assertIn("abc123:dry-run-test.sh", rendered)
        self.assertIn("SUMMARY:", rendered)
        self.assertEqual(Script.objects.count(), script_count)
        self.assertEqual(Input.objects.count(), input_count)

    def test_frontmatter_uid_is_replaced_by_generated_uid(self):
        """
        Verify that frontmatter UID values are ignored.

        The fetch format is intentionally derived from the verified commit hash
        and the basename of the executable source.  Supplying a UID in
        frontmatter must not override that value, otherwise core-script versions
        would continue to depend on manually maintained identifiers.
        """
        content = """---
title: Test script
version: 1
source: scripts/test_script.sh
parent: System
uid: frontmatter-value-must-be-ignored
parameters: []
---
## Description
Test description
"""
        with TemporaryDirectory() as directory:
            parsed = parse_md_to_script(
                content,
                Path(directory),
                "abc123",
            )

        self.assertEqual(parsed.uid, "abc123:test_script.sh")
        self.assertEqual(parsed.sourceFilename, "test_script.sh")

    def test_parameters_must_match_exactly(self):
        """
        Verify that parameter compatibility is checked field by field.

        The old and fetched scripts start with the same parameter.  The test
        proves that the same definition is compatible, then changes its default
        and proves that the script is no longer considered compatible.  Position
        and the remaining parameter fields are also compared by the helper.
        """
        old_script = Script.objects.create(
            name="Old script",
            description="Old description",
            executable_code="script_uploads/downloaded_core_scripts/old/test.sh",
            uid="old:test.sh",
        )
        Input.objects.create(
            script=old_script,
            name="Enabled",
            value_type="BOOLEAN",
            default_value="false",
            position=0,
            mandatory=True,
        )

        fetched_script = type(
            "FetchedScript",
            (),
            {
                "parameters": [
                    Parameter(
                        name="Enabled",
                        type="BOOLEAN",
                        default="false",
                        mandatory=True,
                    )
                ]
            },
        )()
        self.assertTrue(Command._parameters_match(fetched_script, old_script))
        fetched_script.parameters[0].default = "true"
        self.assertFalse(Command._parameters_match(fetched_script, old_script))

    def test_integer_default_matches_database_string(self):
        """
        Verify semantic comparison of fetched YAML numbers and database strings.

        Input.default_value is a Django CharField, while YAML parsers may return
        an unquoted numeric default as an integer.  These representations must
        describe the same database value: integer 0 and string "0" should not
        cause an otherwise unchanged script to be skipped.
        """
        old_script = Script.objects.create(
            name="Old integer default",
            description="Old description",
            executable_code="script_uploads/downloaded_core_scripts/old/integer.sh",
            uid="old:integer.sh",
        )
        Input.objects.create(
            script=old_script,
            name="Minutter",
            value_type="STRING",
            default_value="0",
            position=0,
            mandatory=False,
        )

        fetched_script = type(
            "FetchedScript",
            (),
            {
                "parameters": [
                    Parameter(
                        name="Minutter",
                        type="STRING",
                        default=0,
                        mandatory=False,
                    )
                ]
            },
        )()
        self.assertTrue(Command._parameters_match(fetched_script, old_script))

    def test_parameter_differences_identify_changed_fields(self):
        """
        Verify mismatch details identify which parameter fields changed.

        This protects operators from generic skip messages by checking name,
        type, default, and mandatory differences independently.
        """
        old_script = Script.objects.create(
            name="Mismatch script",
            description="Old",
            executable_code=(
                "script_uploads/downloaded_core_scripts/"
                "os2borgerpc-core-scripts/scripts/mismatch.sh"
            ),
            uid="old:mismatch.sh",
        )
        Input.objects.create(
            script=old_script,
            name="Old name",
            value_type="STRING",
            default_value="old",
            position=0,
            mandatory=False,
        )
        fetched_script = type(
            "FetchedScript",
            (),
            {
                "parameters": [
                    Parameter(
                        name="New name",
                        type="INT",
                        default="new",
                        mandatory=True,
                    )
                ]
            },
        )()

        differences = Command._parameter_differences(
            fetched_script,
            [old_script],
        )
        rendered = "\n".join(differences)
        self.assertIn("name differs", rendered)
        self.assertIn("type differs", rendered)
        self.assertIn("default differs", rendered)
        self.assertIn("mandatory differs", rendered)


class AssociatedScriptMigrationTest(TestCase):
    def setUp(self):
        """
        Create the minimum site and PC group structure needed by policy rows.

        Both old and new Script records use the same two input positions.
        Position matching is important because migration maps old
        AssociatedScriptParameter values to copied inputs on the new Script.
        """
        configuration = Configuration.objects.create(name="merge-config")
        country = Country.objects.create(name="merge-country")
        customer = Customer.objects.create(
            name="merge-customer",
            country=country,
        )
        site = Site.objects.create(
            name="merge-site",
            uid="merge-site",
            configuration=configuration,
            customer=customer,
        )
        self.site = site
        self.group = PCGroup.objects.create(
            name="merge-group",
            site=site,
            configuration=configuration,
            wake_week_plan=None,
        )

        self.old_script = Script.objects.create(
            name="Old merge script",
            description="Old",
            executable_code=(
                "script_uploads/downloaded_core_scripts/"
                "os2borgerpc-core-scripts/old/merge.sh"
            ),
            uid="old:merge.sh",
        )
        # The old and new scripts deliberately share matching input positions
        # so migration can map policy values between their inputs.
        self.new_script = Script.objects.create(
            name="New merge script",
            description="New",
            executable_code="script_uploads/downloaded_core_scripts/new/merge.sh",
            uid="new:merge.sh",
        )
        self.old_input_0 = Input.objects.create(
            script=self.old_script,
            name="Conflict",
            value_type="STRING",
            position=0,
            mandatory=True,
        )
        self.old_input_1 = Input.objects.create(
            script=self.old_script,
            name="Missing on survivor",
            value_type="STRING",
            position=1,
            mandatory=False,
        )
        self.new_input_0 = Input.objects.create(
            script=self.new_script,
            name="Conflict",
            value_type="STRING",
            position=0,
            mandatory=True,
        )
        self.new_input_1 = Input.objects.create(
            script=self.new_script,
            name="Missing on survivor",
            value_type="STRING",
            position=1,
            mandatory=False,
        )

    def test_duplicate_policy_is_merged_without_overwriting_survivor(self):
        """
        Verify duplicate policy merging preserves the intended precedence.

        The PostgreSQL unique constraint prevents creating two associations at
        the same group and position, so this test invokes the merge helper
        directly.  It models a migration with an old association and an existing
        survivor for the new Script:

        * a parameter present on both associations keeps the survivor value;
        * a parameter present only on the old association is copied;
        * parameter values are remapped to inputs belonging to the new Script;
        * the old duplicate association is deleted.
        """
        # The survivor and old association represent the same policy position
        # in normal migration scenarios. They are kept separate here to verify
        # which parameter values win during merging.
        old_association = AssociatedScript.objects.create(
            group=self.group,
            script=self.old_script,
            position=4,
        )
        survivor = AssociatedScript.objects.create(
            group=self.group,
            script=self.new_script,
            position=3,
        )

        AssociatedScriptParameter.objects.create(
            associated_script=old_association,
            input=self.old_input_0,
            string_value="old-conflicting-value",
        )
        AssociatedScriptParameter.objects.create(
            associated_script=old_association,
            input=self.old_input_1,
            string_value="old-only-value",
        )
        AssociatedScriptParameter.objects.create(
            associated_script=survivor,
            input=self.new_input_0,
            string_value="new-surviving-value",
        )

        new_inputs = {
            0: self.new_input_0,
            1: self.new_input_1,
        }
        Command._merge_associated_scripts(
            old_association,
            survivor,
            new_inputs,
        )

        # The old duplicate should be removed, but the survivor's conflicting
        # value and the old-only value should both remain available.
        self.assertFalse(
            AssociatedScript.objects.filter(pk=old_association.pk).exists()
        )
        associations = AssociatedScript.objects.filter(
            group=self.group,
            position=3,
            script=self.new_script,
        )
        self.assertEqual(associations.count(), 1)

        parameters = associations.get().parameters.order_by("input__position")
        self.assertEqual(
            [
                (parameter.input_id, parameter.string_value)
                for parameter in parameters
            ],
            [
                (self.new_input_0.id, "new-surviving-value"),
                (self.new_input_1.id, "old-only-value"),
            ],
        )

    def test_policy_without_duplicate_is_moved_and_parameter_is_remapped(self):
        """
        Verify the normal move path when no duplicate policy exists.

        The old Script association should change only its Script foreign key:
        group and position remain unchanged, and the policy parameter value is
        preserved.  The parameter's Input foreign key must move from the old
        Script input to the copied input at the same position on the new Script.
        This is the case exercised during an ordinary first-time migration.
        """
        old_association = AssociatedScript.objects.create(
            group=self.group,
            script=self.old_script,
            position=5,
        )
        old_parameter = AssociatedScriptParameter.objects.create(
            associated_script=old_association,
            input=self.old_input_0,
            string_value="policy-value",
        )

        Command._move_associations(
            [self.old_script],
            self.new_script,
            {0: self.new_input_0, 1: self.new_input_1},
        )

        old_association.refresh_from_db()
        old_parameter.refresh_from_db()
        self.assertEqual(old_association.script_id, self.new_script.id)
        self.assertEqual(old_parameter.input_id, self.new_input_0.id)
        self.assertEqual(old_parameter.string_value, "policy-value")

    def test_previous_version_lookup_ignores_custom_script_filename_matches(self):
        """
        Verify that a custom script cannot be mistaken for a core-script version.

        A custom executable may use the same basename as a core script, but it
        lives outside the downloaded core-scripts repository path.  Version
        matching must therefore require both an exact basename and the core
        repository path, preventing an unrelated custom script from receiving
        core-script associations or being hidden.
        """
        custom_script = Script.objects.create(
            name="Custom merge script",
            description="Custom",
            executable_code="script_uploads/custom/merge.sh",
            uid="custom:merge.sh",
        )
        fetched_script = type(
            "FetchedScript",
            (),
            {"sourceFilename": "merge.sh"},
        )()

        previous_scripts = Command._find_previous_versions(fetched_script)
        self.assertIn(self.old_script, previous_scripts)
        self.assertNotIn(custom_script, previous_scripts)

    def test_security_and_old_script_migration_preserves_batches(self):
        """
        Verify security-rule migration and historical batch preservation.

        A matching old Script may be referenced by a SecurityProblem and by
        existing Batch rows.  Migration must move the security reference to the
        new Script and hide the old Script, while leaving every existing Batch
        attached to the old Script because Batch is an execution history record.
        """
        security_problem = SecurityProblem.objects.create(
            name="Merge security problem",
            description="Test migration",
            site=self.site,
            security_script=self.old_script,
        )
        batch = Batch.objects.create(
            name="Historical merge batch",
            script=self.old_script,
            site=self.site,
        )

        Command._move_security_problems_and_hide_old_scripts(
            [self.old_script],
            self.new_script,
        )

        security_problem.refresh_from_db()
        batch.refresh_from_db()
        self.old_script.refresh_from_db()
        self.assertEqual(
            security_problem.security_script_id,
            self.new_script.id,
        )
        self.assertEqual(batch.script_id, self.old_script.id)
        self.assertTrue(self.old_script.is_hidden)
