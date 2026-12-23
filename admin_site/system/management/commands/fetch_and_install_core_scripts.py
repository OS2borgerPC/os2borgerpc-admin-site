import os
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from system.models import Script, ScriptTag, Input
from system.script_fetcher import fetch_scripts


# Avoid uploading and deleting executable files on every import when unchanged.
def executable_matches(db_script, source):
    if not db_script.executable_code:
        return False

    with db_script.executable_code.open("rb") as current:
        while True:
            existing_chunk = current.read(64 * 1024)
            source_chunk = source.read(64 * 1024)
            if existing_chunk != source_chunk:
                source.seek(0)
                return False
            if not existing_chunk:
                source.seek(0)
                return True


class Command(BaseCommand):

    """
    Get core scripts from a (correctly formatted) git repo, and insert them in the database, so they can be accessed by site users.
    The selected commit is controlled by CORE_SCRIPT_COMMIT_HASH.
    """

    def add_arguments(self, parser):
        parser.add_argument(
            "--commitHash",
            default=None,
            help="Deprecated: must match CORE_SCRIPT_COMMIT_HASH.",
        )

    def handle(self, *args, **options):
        commit_hash = os.environ.get("CORE_SCRIPT_COMMIT_HASH")
        if not commit_hash:
            raise CommandError("CORE_SCRIPT_COMMIT_HASH must be set.")

        requested_hash = options.get("commitHash")
        if requested_hash is not None:
            if requested_hash != commit_hash:
                raise CommandError(
                    "--commitHash must match CORE_SCRIPT_COMMIT_HASH."
                )
            self.stderr.write(
                self.style.WARNING(
                    "--commitHash is deprecated; use CORE_SCRIPT_COMMIT_HASH instead."
                )
            )

        repo_url = "https://github.com/OS2borgerPC/os2borgerpc-core-scripts.git"
        self.stdout.write(f"Fetching scripts from {repo_url} repository...")
        scripts = fetch_scripts(repo_url, commit_hash)

        for script in scripts:
            if not script.uid:
                self.stderr.write(f"Skipping {script.title}: missing UID.")
                continue
            self.install_script(script)

    def install_script(self, script):
        versioned_name = f'{script.title} (version: {script.version})'
        new_file = None
        storage = Script._meta.get_field("executable_code").storage
        try:
            with transaction.atomic():
                # Lock an existing UID match while validating and applying its update.
                db_script = (
                    Script.objects.select_for_update().filter(uid=script.uid).first()
                )
                # Never let a core script update overwrite a site-local script.
                if db_script and db_script.site_id is not None:
                    self.stderr.write(
                        f"Skipping {script.uid}: UID belongs to a local script."
                    )
                    return

                # Look for legacy row with UID NULL and a match on name/version.
                if db_script is None:
                    db_script = Script.objects.select_for_update().filter(
                        site__isnull=True, uid__isnull=True, name=versioned_name
                    ).first()

                inputs = []
                # Compare the fetched parameters with the db script input rows. Check 
                # for same count and that they remain positionally and type-wise compatible.
                if db_script:
                    inputs = list(
                        db_script.inputs.select_for_update().order_by("position")
                    )
                    # Different counts or types could change the meaning of
                    # stored values.
                    if len(inputs) != len(script.parameters) or any(
                        inp.position != position or inp.value_type != parameter.type
                        for position, (inp, parameter) in enumerate(
                            zip(inputs, script.parameters)
                        )
                    ):
                        self.stderr.write(
                            f"Skipping {script.uid}: incompatible parameters."
                        )
                        return
                else:
                    # No UID or eligible name/version match exists; create a
                    # global script.
                    db_script = Script(site=None)

                with open(script.sourcePath, "rb") as source:
                    # Avoid writing a duplicate executable when the stored
                    # content is unchanged.
                    if not db_script.pk or not executable_matches(db_script, source):
                        field = Script._meta.get_field("executable_code")
                        filename = field.generate_filename(
                            db_script, Path(script.sourcePath).name
                        )
                        new_file = storage.save(
                            filename, File(source), max_length=field.max_length
                        )
                        db_script.executable_code = new_file

                db_script.name = versioned_name
                db_script.description = script.description
                db_script.uid = script.uid
                db_script.is_security_script = script.security
                db_script.is_hidden = script.hidden
                db_script.save()

                tag, _ = ScriptTag.objects.get_or_create(name=script.tag)
                db_script.tags.add(tag)

                for position, parameter in enumerate(script.parameters):
                    # Reuse compatible inputs; otherwise create inputs for a new script.
                    if inputs:
                        inp = inputs[position]
                    else:
                        inp = Input(
                            script=db_script, position=position, value_type=parameter.type
                        )
                    inp.name = parameter.name
                    inp.default_value = parameter.default
                    inp.mandatory = parameter.mandatory
                    inp.save()
        except Exception:
            # A database rollback cannot undo a storage write, so clean up its new file.
            if new_file is not None:
                storage.delete(new_file)
            raise
