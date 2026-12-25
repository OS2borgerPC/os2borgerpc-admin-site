import os
import runpy
from unittest.mock import patch

from django.conf import settings
from django.contrib.staticfiles.storage import StaticFilesStorage
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, storages
from django.test import SimpleTestCase, TestCase, override_settings

from django.core.mail import EmailMessage
from django.contrib.auth.models import User
from google.auth.credentials import AnonymousCredentials
from storages.backends.gcloud import GoogleCloudStorage

from account.models import UserProfile
from os2borgerpc_admin import settings as project_settings

print("FILE", os.path.dirname(__file__))

parent_directory = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


# setup account_userprofile, auth_user, securityproblem
class SimpleTest(TestCase):
    def setUp(self):
        site_user = User.objects.create_superuser(
            "danni", "danni@magenta-aps.dk", "hejsa"
        )
        test_user = User.objects.create_superuser(
            "test", "test@magenta-aps.dk", "hejsa"
        )
        # security_problem = SecurityProblem.objects.create(name='Keyboard',
        # uid='KEYBOARD', description='Usb keyboard added.',
        # level='High', script_id=1, site_id=1)
        UserProfile.objects.create(user=site_user)
        UserProfile.objects.create(user=test_user)

    def test_basic_addition(self):
        """
        Tests that 1 + 1 always equals 2.
        """
        self.assertEqual(1 + 1, 2)

    def test_notify_user(self):
        """Send an email to users with email addresses."""
        data = "KEYBOARD, Summary, Raw data"
        split = data.split(",")
        email_list = []
        user_profiles = UserProfile.objects.all()
        for up in user_profiles:
            if up.user.email is not None:
                email_list.append(User.objects.get(id=up.user_id).email)

        message = EmailMessage(split[0], split[1], settings.ADMIN_EMAIL, email_list)

        self.assertEqual(len(email_list), 2)
        self.assertEqual(message.send(), 1)


class StorageConfigurationTests(SimpleTestCase):
    def test_local_storage_when_no_bucket_is_configured(self):
        """Use local file storage and staticfiles storage without a Google bucket."""
        with patch.dict(os.environ, {"GS_BUCKET_NAME": ""}):
            configured = runpy.run_path(project_settings.__file__)

        self.assertEqual(
            configured["STORAGES"],
            {
                "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
                },
            },
        )
        with override_settings(STORAGES=configured["STORAGES"]):
            self.assertIsInstance(storages["default"], FileSystemStorage)
            self.assertIsInstance(storages["staticfiles"], StaticFilesStorage)

    def test_google_storage_preserves_staticfiles_and_bucket_settings(self):
        """Use Google storage while preserving staticfiles and bucket settings."""
        credentials = object()
        env = {
            "GS_BUCKET_NAME": "test-bucket",
            "GS_CREDENTIALS_FILE": "/test/credentials.json",
            "GS_CUSTOM_ENDPOINT": "https://storage.example.invalid",
        }
        with patch.dict(os.environ, env):
            with patch(
                "google.oauth2.service_account.Credentials.from_service_account_file",
                return_value=credentials,
            ) as load_credentials:
                configured = runpy.run_path(project_settings.__file__)

        load_credentials.assert_called_once_with("/test/credentials.json")
        self.assertEqual(
            configured["STORAGES"]["default"]["BACKEND"],
            "storages.backends.gcloud.GoogleCloudStorage",
        )
        self.assertEqual(
            configured["STORAGES"]["staticfiles"]["BACKEND"],
            "django.contrib.staticfiles.storage.StaticFilesStorage",
        )
        self.assertEqual(configured["GS_BUCKET_NAME"], "test-bucket")
        self.assertIs(configured["GS_CREDENTIALS"], credentials)
        self.assertFalse(configured["GS_QUERYSTRING_AUTH"])
        self.assertFalse(configured["GS_FILE_OVERWRITE"])
        self.assertEqual(
            configured["GS_CUSTOM_ENDPOINT"], "https://storage.example.invalid"
        )
        with override_settings(
            STORAGES=configured["STORAGES"],
            GS_BUCKET_NAME=configured["GS_BUCKET_NAME"],
            GS_CREDENTIALS=credentials,
        ):
            self.assertIsInstance(storages["default"], GoogleCloudStorage)
            self.assertIsInstance(storages["staticfiles"], StaticFilesStorage)


class GoogleCloudStorageTests(SimpleTestCase):
    def test_save_and_public_url_with_google_client(self):
        """Save through the Google client and generate a public URL without network access."""
        storage = GoogleCloudStorage(
            project_id="test-project",
            bucket_name="test-bucket",
            credentials=AnonymousCredentials(),
            querystring_auth=False,
            file_overwrite=True,
        )
        content = ContentFile(b"test", name="report.txt")

        with patch("google.cloud.storage.bucket.Bucket.get_blob", return_value=None):
            with patch(
                "google.cloud.storage.blob.Blob.upload_from_file", autospec=True
            ) as upload:
                self.assertEqual(
                    storage.save("folder/report.txt", content), "folder/report.txt"
                )

        upload.assert_called_once()
        blob, uploaded_content = upload.call_args.args
        self.assertIs(uploaded_content, content)
        self.assertEqual(blob.name, "folder/report.txt")
        self.assertEqual(
            {
                key: upload.call_args.kwargs[key]
                for key in ("rewind", "size", "predefined_acl", "content_type")
            },
            {
                "rewind": True,
                "size": 4,
                "predefined_acl": None,
                "content_type": "text/plain",
            },
        )
        self.assertEqual(
            storage.url("folder/report.txt"),
            "https://storage.googleapis.com/test-bucket/folder/report.txt",
        )
