import os

import django
from django.core.management.base import BaseCommand
from django.db import transaction
from system.models import (
    AssociatedScript,
    Batch,
    Input,
    Script,
    ScriptTag,
    SecurityProblem,
)
from system.script_fetcher import fetch_scripts

class Command(BaseCommand):

    """
    Fetch core scripts from a correctly formatted Git repository and add new
    script versions to the database.

    Each script is identified by a UID made from the verified commit hash and
    source filename. Scripts with matching parameters may migrate policy and
    security-rule associations to the new version while preserving batch history.
    Parameter changes prevent migration.

    Example:
        manage.py fetch_and_install_core_scripts --commitHash b3a791b52bc9937c6cb168c706ee003b0666fc93

    Use --dry-run to report proposed changes without writing to the database.
    """

    def add_arguments(self, parser):
        parser.add_argument("--commitHash", required=True)
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Analyze fetched scripts without changing the database.",
        )

    def handle(self, *args, **options):
        repo_url = "https://github.com/OS2borgerPC/os2borgerpc-core-scripts.git"
        dry_run = options["dry_run"]
        mode = "DRY RUN" if dry_run else "FETCH"
        self.stdout.write(f"{mode}: Fetching scripts from {repo_url}...")
        scripts = fetch_scripts(repo_url, options['commitHash'])

        summary = {
            "created": 0,
            "unchanged": 0,
            "skipped": 0,
            "hidden": 0,
            "inputs_created": 0,
            "associations_moved": 0,
            "security_problems_moved": 0,
            "batches_preserved": 0,
        }

        for script in scripts:
            versionedName = f'{script.title} (version: {script.version})'
            if Script.objects.filter(uid=script.uid).exists():
                summary["unchanged"] += 1
                self.stdout.write(
                    f"UNCHANGED: {versionedName} [{script.uid}]"
                )
                continue

            previous_scripts = self._find_previous_versions(script)
            matching_previous_scripts = [
                previous
                for previous in previous_scripts
                if self._parameters_match(script, previous)
            ]

            if previous_scripts and not matching_previous_scripts:
                summary["skipped"] += 1
                differences = self._parameter_differences(
                    script,
                    previous_scripts,
                )
                prefix = "WOULD SKIP" if dry_run else "SKIP"
                self.stderr.write(
                    f"{prefix}: {versionedName} [{script.uid}] - "
                    f"parameters differ from existing script "
                    f"'{script.sourceFilename}'."
                )
                for difference in differences:
                    self.stderr.write(f"  {difference}")
                continue

            old_ids = [old.id for old in matching_previous_scripts]
            association_count = (
                AssociatedScript.objects.filter(script_id__in=old_ids).count()
                if old_ids else 0
            )
            security_problem_count = (
                SecurityProblem.objects.filter(
                    security_script_id__in=old_ids
                ).count()
                if old_ids else 0
            )
            batch_count = (
                Batch.objects.filter(script_id__in=old_ids).count()
                if old_ids else 0
            )

            if dry_run:
                prefix = "WOULD CREATE"
                if matching_previous_scripts:
                    prefix = "WOULD CREATE NEW VERSION"
                summary["created"] += 1
                summary["hidden"] += len(matching_previous_scripts)
                summary["inputs_created"] += len(script.parameters)
                summary["associations_moved"] += association_count
                summary["security_problems_moved"] += security_problem_count
                summary["batches_preserved"] += batch_count
                self.stdout.write(
                    f"{prefix}: {versionedName} [{script.uid}]"
                )
                if matching_previous_scripts:
                    self.stdout.write(
                        f"  Previous script IDs: "
                        f"{', '.join(str(old.id) for old in matching_previous_scripts)}"
                    )
                    self.stdout.write(
                        f"  Would move {association_count} AssociatedScript row(s)"
                    )
                    self.stdout.write(
                        f"  Would move {security_problem_count} "
                        f"SecurityProblem row(s)"
                    )
                    self.stdout.write(
                        f"  Would preserve {batch_count} Batch row(s)"
                    )
                    self.stdout.write(
                        f"  Would hide {len(matching_previous_scripts)} "
                        f"old script row(s)"
                    )
                continue

            with transaction.atomic():
                with open(script.sourcePath, 'rb') as file:
                    db_script = Script.objects.create(
                        name=versionedName,
                        description=script.description,
                        site=None,
                        executable_code=django.core.files.File(file),
                        is_security_script=script.security,
                        is_hidden=script.hidden,
                        maintained_by_magenta=False,
                        feature_permission=None,
                        uid=script.uid,
                    )

                tag, created = ScriptTag.objects.get_or_create(name=script.tag)
                db_script.tags.add(tag)

                new_inputs = {}
                for position, parameter in enumerate(script.parameters):
                    new_inputs[position] = Input.objects.create(
                        script=db_script,
                        name=parameter.name,
                        value_type=parameter.type,
                        default_value=parameter.default,
                        position=position,
                        mandatory=parameter.mandatory,
                    )
                    summary["inputs_created"] += 1

                if matching_previous_scripts:
                    self._move_associations(
                        matching_previous_scripts,
                        db_script,
                        new_inputs,
                    )
                    self._move_security_problems_and_hide_old_scripts(
                        matching_previous_scripts,
                        db_script,
                    )

            summary["created"] += 1
            summary["hidden"] += len(matching_previous_scripts)
            summary["associations_moved"] += association_count
            summary["security_problems_moved"] += security_problem_count
            summary["batches_preserved"] += batch_count
            self.stdout.write(
                f"CREATED: {versionedName} [{script.uid}]"
            )

        self.stdout.write(
            "SUMMARY: "
            f"created={summary['created']}, "
            f"unchanged={summary['unchanged']}, "
            f"skipped={summary['skipped']}, "
            f"hidden={summary['hidden']}, "
            f"inputs_created={summary['inputs_created']}, "
            f"associations_moved={summary['associations_moved']}, "
            f"security_problems_moved="
            f"{summary['security_problems_moved']}, "
            f"batches_preserved={summary['batches_preserved']}"
        )

    @staticmethod
    def _parameters_match(fetched_script, database_script):
        fetched_parameters = [
            (
                position,
                parameter.name,
                parameter.type,
                None if parameter.default is None else str(parameter.default),
                parameter.mandatory,
            )
            for position, parameter in enumerate(fetched_script.parameters)
        ]
        database_parameters = [
            (
                parameter.position,
                parameter.name,
                parameter.value_type,
                parameter.default_value,
                parameter.mandatory,
            )
            for parameter in database_script.inputs.order_by("position")
        ]
        return fetched_parameters == database_parameters

    @staticmethod
    def _parameter_differences(fetched_script, previous_scripts):
        differences = []
        for database_script in previous_scripts:
            fetched_parameters = list(fetched_script.parameters)
            database_parameters = list(
                database_script.inputs.order_by("position")
            )
            maximum_position = max(
                len(fetched_parameters),
                len(database_parameters),
            )

            for position in range(maximum_position):
                fetched_parameter = (
                    fetched_parameters[position]
                    if position < len(fetched_parameters)
                    else None
                )
                database_parameter = (
                    database_parameters[position]
                    if position < len(database_parameters)
                    else None
                )

                if fetched_parameter is None:
                    differences.append(
                        f"Position {position}: extra database parameter "
                        f"'{database_parameter.name}'"
                    )
                    continue
                if database_parameter is None:
                    differences.append(
                        f"Position {position}: extra fetched parameter "
                        f"'{fetched_parameter.name}'"
                    )
                    continue

                if fetched_parameter.name != database_parameter.name:
                    differences.append(
                        f"Position {position}: name differs "
                        f"(database='{database_parameter.name}', "
                        f"fetched='{fetched_parameter.name}')"
                    )
                if fetched_parameter.type != database_parameter.value_type:
                    differences.append(
                        f"Position {position}: type differs "
                        f"(database='{database_parameter.value_type}', "
                        f"fetched='{fetched_parameter.type}')"
                    )

                fetched_default = (
                    None
                    if fetched_parameter.default is None
                    else str(fetched_parameter.default)
                )
                if fetched_default != database_parameter.default_value:
                    differences.append(
                        f"Position {position}: default differs "
                        f"(database={database_parameter.default_value!r}, "
                        f"fetched={fetched_default!r})"
                    )
                if (
                    fetched_parameter.mandatory
                    != database_parameter.mandatory
                ):
                    differences.append(
                        f"Position {position}: mandatory differs "
                        f"(database={database_parameter.mandatory}, "
                        f"fetched={fetched_parameter.mandatory})"
                    )

        return differences

    @staticmethod
    def _find_previous_versions(script):
        previous_scripts = []
        for database_script in Script.objects.filter(site=None).iterator():
            executable_path = str(database_script.executable_code)
            if (
                executable_path.startswith(
                    "script_uploads/downloaded_core_scripts/"
                    "os2borgerpc-core-scripts/"
                )
                and
                os.path.basename(executable_path) == script.sourceFilename
            ):
                previous_scripts.append(database_script)
        return previous_scripts

    @staticmethod
    def _move_associations(previous_scripts, new_script, new_inputs):
        previous_ids = [old.id for old in previous_scripts]

        for associated_script in AssociatedScript.objects.filter(
            script_id__in=previous_ids
        ).select_related("group").iterator():
            duplicate = AssociatedScript.objects.filter(
                group_id=associated_script.group_id,
                position=associated_script.position,
                script=new_script,
            ).exclude(pk=associated_script.pk).first()

            if duplicate:
                Command._merge_associated_scripts(
                    associated_script,
                    duplicate,
                    new_inputs,
                )
                continue

            for policy_parameter in associated_script.parameters.select_related("input").iterator():
                new_input = new_inputs.get(policy_parameter.input.position)
                if new_input:
                    policy_parameter.input = new_input
                    policy_parameter.save(update_fields=["input"])

            associated_script.script = new_script
            associated_script.save(update_fields=["script"])

    @staticmethod
    def _merge_associated_scripts(old_association, survivor, new_inputs):
        for survivor_parameter in survivor.parameters.select_related("input").iterator():
            new_input = new_inputs.get(survivor_parameter.input.position)
            if new_input and survivor_parameter.input_id != new_input.id:
                survivor_parameter.input = new_input
                survivor_parameter.save(update_fields=["input"])

        for old_parameter in old_association.parameters.select_related("input").iterator():
            new_input = new_inputs.get(old_parameter.input.position)
            if not new_input:
                continue
            if survivor.parameters.filter(input=new_input).exists():
                continue

            survivor.parameters.create(
                input=new_input,
                string_value=old_parameter.string_value,
                file_value=old_parameter.file_value,
            )

        old_association.delete()

    @staticmethod
    def _move_security_problems_and_hide_old_scripts(previous_scripts, new_script):
        old_ids = [old.id for old in previous_scripts]
        SecurityProblem.objects.filter(
            security_script_id__in=old_ids
        ).update(security_script=new_script)
        Script.objects.filter(id__in=old_ids).update(is_hidden=True)
