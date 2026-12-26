"""HTTP contracts for the client-facing XML-RPC methods.

The tests use Django's HTTP test client and the real XML-RPC dispatcher, not a
running web server. External integrations are mocked; database changes and
XML-RPC responses are checked through the same methods a PC client can call.
"""

# Client usage checked on 2026-12-23 in os2borgerpc-client (client-key branch,
# commit 21c55f2):
# - Call sites found: register_new_computer, send_status_info, get_instructions,
#   push_config_keys and push_security_events.
# - No call sites found in that repository for the seven login/logout wrappers.
#
# Community scripts checked on 2026-12-25 (main branch, commit 6368500):
# - Cicero: citizen_login and citizen_logout.
# - Quria: general_citizen_login and general_citizen_logout.
# - SMS: sms_login, sms_login_finalize and general_citizen_logout.
# - Scripts also indirectly use push_config_keys and push_security_events.
# No sms_logout endpoint call was found in the checked client or scripts.
# Other clients or deployed scripts may use any of these methods. The server
# also exposes register_new_computer_v2 and send_status_info_v2.

import hashlib
import tempfile
import xmlrpc.client
from datetime import datetime, time
from unittest.mock import patch

from django.conf import settings
from django.core.files.base import ContentFile
from django.test import Client, TestCase, override_settings

from system.models import (
    Batch,
    Citizen,
    Configuration,
    ConfigurationEntry,
    Job,
    LoginLog,
    PC,
    Script,
    SecurityEvent,
    SecurityProblem,
    Site,
)


class XMLRPCContractTests(TestCase):
    key = "a" * 64
    wrong_key = "b" * 64

    # Shared fixtures and HTTP helpers

    def setUp(self):
        """Create an activated PC with a stored key and mock external services."""
        self.client = Client(enforce_csrf_checks=True)
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        media_settings = override_settings(
            MEDIA_ROOT=media.name,
            CITIZEN_LOGIN_API_VALIDATOR="system.utils.cicero_validate",
        )
        media_settings.enable()
        self.addCleanup(media_settings.disable)

        self.site = Site.objects.create(
            name="Contract site",
            uid="contract-site",
            configuration=Configuration.objects.create(name="site-config"),
        )
        self.pc = PC.objects.create(
            name="Contract PC",
            uid="contract-pc",
            mac="00:11:22:33:44:55",
            site=self.site,
            configuration=Configuration.objects.create(name="pc-config"),
            is_activated=True,
            client_key_hash=hashlib.sha256(self.key.encode("ascii")).hexdigest(),
        )

        self.cicero = self.start_patch(
            "system.utils.cicero_validate", return_value="patron-123"
        )
        self.quria = self.start_patch("system.rpc.quria_login_validate", return_value=2)
        self.sms = self.start_patch("system.rpc.send_password_sms", return_value=True)
        self.booking = self.start_patch(
            "system.rpc.easy_appointments_booking_validate", return_value=(30, "")
        )
        self.notify = self.start_patch("system.utils.notify_users")

    def start_patch(self, target, **kwargs):
        patcher = patch(target, **kwargs)
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock

    def call(self, method, *args, path="/admin-xml/"):
        """Send an XML-RPC request and decode its single response value."""
        request = xmlrpc.client.dumps(args, methodname=method, allow_none=True)
        response = self.client.post(path, data=request, content_type="text/xml")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "text/xml")
        values, _ = xmlrpc.client.loads(response.content)
        self.assertEqual(len(values), 1)
        return values[0]

    def assert_fault(self, message, method, *args):
        """Check an XML-RPC fault, which is returned inside an HTTP 200 response."""
        with self.assertRaises(xmlrpc.client.Fault) as error:
            self.call(method, *args)
        self.assertIn(message, error.exception.faultString)

    def test_http_get_lists_registered_methods(self):
        """The service method listing includes every configured XML-RPC method."""
        response = self.client.get("/admin-xml/")
        self.assertEqual(response.status_code, 200)
        for _, method_name in settings.XMLRPC_METHODS:
            with self.subTest(method_name=method_name):
                self.assertContains(response, method_name)

    def make_script(self, name="script", code=b"echo hello"):
        script = Script.objects.create(name=name, description="", site=self.site)
        script.executable_code.save(name + ".sh", ContentFile(code))
        return script

    def make_job(self):
        script = self.make_script()
        batch = Batch.objects.create(name="batch", script=script, site=self.site)
        return Job.objects.create(batch=batch, pc=self.pc)

    # PC registration, heartbeat, instructions and reporting

    def test_registration_names_and_signatures(self):
        """Both registration names create inactive PCs and reject invalid requests."""
        for index, method in enumerate(
            ("register_new_computer", "register_new_computer_v2")
        ):
            with self.subTest(method=method):
                mac = f"00:00:00:00:00:0{index}"
                args = [mac, f"New PC {index}"]
                if method == "register_new_computer":
                    # The older signature includes an unused distribution argument.
                    args.append(None)
                args.extend((self.site.uid, {"hostname": "client"}, self.key.upper()))
                uid = self.call(method, *args)
                self.assertEqual(uid, hashlib.md5(mac.encode()).hexdigest())
                pc = PC.objects.get(uid=uid)
                self.assertFalse(pc.is_activated)
                self.assertEqual(pc.client_key_hash, self.pc.client_key_hash)
                self.assertEqual(pc.configuration.get("hostname"), "client")
                self.assert_fault("already registered", method, *args)

        self.assert_fault(
            "does not match any sites",
            "register_new_computer",
            "00:00:00:00:00:09",
            "Bad site",
            None,
            "missing-site",
            {},
            self.key,
        )
        self.assert_fault(
            "malformed client_key",
            "register_new_computer",
            "00:00:00:00:00:10",
            "Bad key",
            None,
            self.site.uid,
            {},
            "short",
        )

    def test_registration_reuses_existing_configuration(self):
        """Registration replaces stale entries in a reused configuration."""
        mac = "00:00:00:00:00:21"
        name = "Reused PC"
        uid = hashlib.md5(mac.encode()).hexdigest()
        config = Configuration.objects.create(name=f"{self.site.uid}_{name}_{uid}")
        ConfigurationEntry.objects.create(
            owner_configuration=config, key="stale", value="old"
        )

        result = self.call(
            "register_new_computer",
            mac,
            name,
            None,
            self.site.uid,
            {"hostname": "new"},
            self.key,
        )

        self.assertEqual(result, uid)
        self.assertEqual(PC.objects.get(uid=uid).configuration, config)
        self.assertEqual(config.get("hostname"), "new")
        self.assertFalse(config.entries.filter(key="stale").exists())

    def test_registration_without_key_and_duplicate_bootstrap(self):
        """A duplicate registration stores a key only after the PC is activated."""
        mac = "00:00:00:00:00:20"
        args = (mac, "Existing PC", None, self.site.uid, {})
        uid = self.call("register_new_computer", *args)
        pc = PC.objects.get(uid=uid)
        self.assertIsNone(pc.client_key_hash)

        self.assert_fault("already registered", "register_new_computer", *args, self.key)
        pc.refresh_from_db()
        self.assertIsNone(pc.client_key_hash)

        pc.is_activated = True
        pc.save(update_fields=["is_activated"])
        self.assert_fault("already registered", "register_new_computer", *args, self.key)
        pc.refresh_from_db()
        self.assertEqual(pc.client_key_hash, self.pc.client_key_hash)

    def test_status_names_update_jobs_and_heartbeat(self):
        """Both status methods update job results and the PC's last-seen time."""
        job = self.make_job()
        job_data = [
            {
                "id": job.pk,
                "status": Job.DONE,
                "started": "",
                "finished": "",
                "log_output": "completed",
            }
        ]
        for method, args in (
            ("send_status_info", (self.pc.uid, None, job_data, None, self.key)),
            ("send_status_info_v2", (self.pc.uid, job_data, self.key)),
        ):
            with self.subTest(method=method):
                job.status = Job.NEW
                job.save(update_fields=["status"])
                self.pc.last_seen = None
                self.pc.save(update_fields=["last_seen"])
                self.assertEqual(self.call(method, *args), 0)
                job.refresh_from_db()
                self.pc.refresh_from_db()
                self.assertEqual(job.status, Job.DONE)
                self.assertEqual(job.log_output, "completed")
                self.assertIsNotNone(self.pc.last_seen)

    def test_get_instructions_delivers_job_and_updates_status(self):
        """Fetching instructions submits a new job, so it is not delivered twice."""
        job = self.make_job()
        result = self.call("get_instructions", self.pc.uid, self.key)
        self.assertEqual(set(result), {"jobs", "security_scripts", "configuration"})
        self.assertEqual(result["security_scripts"], [])
        self.assertEqual(result["configuration"]["uid"], self.pc.uid)
        self.assertEqual(
            result["jobs"],
            [
                {
                    "id": job.pk,
                    "name": "script",
                    "status": Job.SUBMITTED,
                    "parameters": [],
                    "executable_code": "echo hello",
                }
            ],
        )
        job.refresh_from_db()
        self.assertEqual(job.status, Job.SUBMITTED)
        self.assertEqual(
            self.call("get_instructions", self.pc.uid, self.key)["jobs"], []
        )

    def test_get_instructions_delivers_security_script(self):
        """Security scripts include the rule ID in their name and executable code."""
        script = self.make_script(code=b"echo %SECURITY_PROBLEM_UID%")
        problem = SecurityProblem.objects.create(
            name="Rule", site=self.site, security_script=script
        )
        result = self.call("get_instructions", self.pc.uid, self.key)
        self.assertEqual(
            result["security_scripts"],
            [
                {
                    "name": f"script{script.pk}_problem{problem.pk}",
                    "executable_code": f"echo {problem.pk}",
                }
            ],
        )

    def test_push_config_keys_updates_allowed_values_only(self):
        """Ordinary configuration is saved; protected control-plane keys are not."""
        result = self.call(
            "push_config_keys",
            self.pc.uid,
            {"hostname": "new-host", "admin_url": "https://not-allowed.example"},
            self.key,
        )
        self.assertIs(result, True)
        self.assertEqual(self.pc.configuration.get("hostname"), "new-host")
        self.assertFalse(
            ConfigurationEntry.objects.filter(
                owner_configuration=self.pc.configuration, key="admin_url"
            ).exists()
        )

    def test_push_security_events_stores_valid_event(self):
        """Valid events are stored and notified; unknown rule IDs are ignored."""
        script = self.make_script()
        problem = SecurityProblem.objects.create(
            name="Rule", site=self.site, security_script=script
        )
        result = self.call(
            "push_security_events",
            self.pc.uid,
            [f"20250102123456,{problem.pk},Detected", "20250102123456,999999,Ignored"],
            self.key,
        )
        self.assertEqual(result, 0)
        event = SecurityEvent.objects.get()
        self.assertEqual(event.problem, problem)
        self.assertEqual(event.pc, self.pc)
        self.assertEqual(event.summary, "Detected")
        self.assertEqual(event.occurred_time, datetime(2025, 1, 2, 12, 34, 56))
        self.notify.assert_called_once()

    @override_settings(DEBUG=False, SERVER_EMAIL="admin@example.invalid")
    def test_push_security_events_ignores_invalid_event(self):
        """Malformed event records are ignored with this email configuration."""
        self.assertEqual(
            self.call("push_security_events", self.pc.uid, ["invalid"], self.key), 0
        )
        self.assertFalse(SecurityEvent.objects.exists())
        self.notify.assert_not_called()

    # Citizen and SMS login, booking and logout

    def test_citizen_login_contract_and_invalid_credentials(self):
        """Cicero login returns allowed minutes and a citizen hash, or zero."""
        result = self.call("citizen_login", "card", "1234", self.pc.uid, True, self.key)
        citizen_hash = hashlib.sha512(b"patron-123").hexdigest()
        self.assertEqual(result, [60, citizen_hash])
        self.assertTrue(Citizen.objects.get(citizen_id=citizen_hash).logged_in)
        self.cicero.assert_called_once_with("card", "1234", self.site)

        self.cicero.return_value = None
        self.assertEqual(
            self.call("citizen_login", "bad", "0000", self.pc.uid, False, self.key), 0
        )

    def test_general_citizen_login_quria_and_booking(self):
        """Quria and booking results determine login time, status and log ID."""
        data = {"citizen_identifier": "card", "pincode": "1234", "save_log": True}
        result = self.call("general_citizen_login", self.pc.uid, "quria", data, self.key)
        citizen_hash = hashlib.sha512(b"card").hexdigest()
        self.assertEqual(result[:2], [60, citizen_hash])
        self.assertEqual(LoginLog.objects.get(pk=result[2]).identifier, "card")
        self.quria.assert_called_once_with(self.site, "card", "1234")

        self.quria.return_value = 1
        self.assertEqual(
            self.call("general_citizen_login", self.pc.uid, "quria", data, self.key),
            [0, "blocked", ""],
        )
        self.quria.return_value = 0
        self.assertEqual(
            self.call("general_citizen_login", self.pc.uid, "quria", data, self.key),
            [0, "", ""],
        )

        self.quria.return_value = 2
        booking_data = {
            "citizen_identifier": "another-card",
            "pincode": "1234",
            "pc_name": self.pc.name,
            "require_booking": True,
        }
        result = self.call(
            "general_citizen_login", self.pc.uid, "quria", booking_data, self.key
        )
        self.assertEqual(result, [30, hashlib.sha512(b"another-card").hexdigest(), ""])
        self.booking.assert_called_once()
        self.booking.return_value = (None, "")
        self.assertEqual(
            self.call(
                "general_citizen_login", self.pc.uid, "quria", booking_data, self.key
            ),
            [0, "no_booking", ""],
        )

    def test_sms_login_success_and_failure(self):
        """SMS login reports allowed time and either a citizen hash or SMS failure."""
        args = (
            "+4512345678",
            "Your code",
            self.pc.uid,
            False,
            None,
            False,
            None,
            None,
            False,
        )
        citizen_hash = hashlib.sha512(b"12345678").hexdigest()
        self.assertEqual(self.call("sms_login", *args, self.key), [60, citizen_hash])
        self.sms.assert_called_with("+4512345678", "Your code", self.site)
        self.sms.return_value = False
        self.assertEqual(self.call("sms_login", *args, self.key), [60, "sms_failed"])

    def test_sms_login_finalize_creates_citizen_and_login_log(self):
        """Finalizing an SMS login marks the citizen logged in and returns a log ID."""
        result = self.call(
            "sms_login_finalize",
            "12345678",
            self.pc.uid,
            False,
            True,
            False,
            None,
            None,
            self.key,
        )
        self.assertEqual(LoginLog.objects.get(pk=result).identifier, "12345678")
        citizen_hash = hashlib.sha512(b"12345678").hexdigest()
        self.assertTrue(Citizen.objects.get(citizen_id=citizen_hash).logged_in)

    def test_logout_methods_and_unmapped_client_key(self):
        """All logout methods clear login state; two also update the login log."""
        citizen = Citizen.objects.create(
            citizen_id="citizen-hash",
            site=self.site,
            last_successful_login=datetime(2025, 1, 1),
            logged_in=True,
        )
        log = LoginLog.objects.create(
            identifier="card",
            site=self.site,
            date=datetime(2025, 1, 1).date(),
            login_time=time(0, 0),
            logout_time=time(0, 0),
        )
        with patch("system.rpc.datetime", wraps=datetime) as clock:
            clock.now.return_value = datetime(2025, 1, 1, 12, 30)
            for method in ("citizen_logout", "sms_logout", "general_citizen_logout"):
                # Logout has no PC mapping: missing and nonmatching keys are accepted.
                for key_args in ((), (self.wrong_key,)):
                    with self.subTest(method=method, key_args=key_args):
                        citizen.logged_in = True
                        citizen.save(update_fields=["logged_in"])
                        log.logout_time = time(0, 0)
                        log.save(update_fields=["logout_time"])
                        args = [citizen.citizen_id]
                        if method != "citizen_logout":
                            args.append(log.pk)
                        self.assertEqual(self.call(method, *args, *key_args), 0)
                        citizen.refresh_from_db()
                        self.assertFalse(citizen.logged_in)
                        log.refresh_from_db()
                        expected = (
                            time(0, 0) if method == "citizen_logout" else time(12, 30)
                        )
                        self.assertEqual(log.logout_time, expected)
                with self.subTest(method=method, key_args=("short",)):
                    args = [citizen.citizen_id]
                    if method != "citizen_logout":
                        args.append(log.pk)
                    self.assert_fault("malformed client_key", method, *args, "short")

    # Client-key behavior shared across methods and legacy compatibility paths

    def test_pc_scoped_methods_reject_missing_wrong_and_malformed_keys(self):
        """A PC with a stored key rejects all three invalid key cases."""
        methods = (
            ("send_status_info", (self.pc.uid, None, [], None)),
            ("send_status_info_v2", (self.pc.uid, [])),
            ("get_instructions", (self.pc.uid,)),
            ("push_config_keys", (self.pc.uid, {"hostname": "new"})),
            ("push_security_events", (self.pc.uid, [])),
            ("citizen_login", ("card", "1234", self.pc.uid, False)),
            ("general_citizen_login", (self.pc.uid, "quria", {})),
            (
                "sms_login",
                ("12345678", "code", self.pc.uid, False, None, False, None, None, False),
            ),
            (
                "sms_login_finalize",
                ("12345678", self.pc.uid, False, False, False, None, None),
            ),
        )
        for method, args in methods:
            for key_args, message in (
                ((), "missing client_key"),
                ((None,), "missing client_key"),
                ((self.wrong_key,), "mismatched client_key"),
                (("short",), "malformed client_key"),
            ):
                with self.subTest(method=method, key_args=key_args):
                    self.assert_fault(message, method, *args, *key_args)
        self.cicero.assert_not_called()
        self.quria.assert_not_called()
        self.sms.assert_not_called()

    def test_legacy_pc_bootstraps_key_and_inactive_pc_does_not(self):
        """An activated keyless PC accepts legacy calls and stores its first key."""
        self.pc.client_key_hash = None
        self.pc.save(update_fields=["client_key_hash"])
        self.assertEqual(
            self.call("get_instructions", self.pc.uid)["configuration"]["uid"],
            self.pc.uid,
        )
        self.pc.refresh_from_db()
        self.assertIsNone(self.pc.client_key_hash)
        self.call("get_instructions", self.pc.uid, "  " + self.key.upper() + "  ")
        self.pc.refresh_from_db()
        self.assertEqual(
            self.pc.client_key_hash, hashlib.sha256(self.key.encode("ascii")).hexdigest()
        )

        self.pc.client_key_hash = None
        self.pc.is_activated = False
        self.pc.save(update_fields=["client_key_hash", "is_activated"])
        self.assertEqual(self.call("get_instructions", self.pc.uid, self.key), {})
        self.pc.refresh_from_db()
        self.assertIsNone(self.pc.client_key_hash)

    def test_legacy_site_uid_login_fallback_and_url_alias(self):
        """Legacy site-UID logins lack PC-bound key checks; /xmlrpc/ also works."""
        self.assertEqual(
            self.call(
                "citizen_login",
                "card",
                "1234",
                self.site.uid,
                False,
                self.wrong_key,
                path="/xmlrpc/",
            ),
            60,
        )
        self.cicero.assert_called_once_with("card", "1234", self.site)
        self.assertEqual(
            self.call(
                "sms_login",
                "+4512345678",
                "code",
                self.site.uid,
                False,
                None,
                False,
                None,
                None,
                False,
                self.wrong_key,
            ),
            [60, hashlib.sha512(b"12345678").hexdigest()],
        )
        log_id = self.call(
            "sms_login_finalize",
            "12345678",
            self.site.uid,
            False,
            True,
            False,
            None,
            None,
            self.wrong_key,
        )
        self.assertEqual(LoginLog.objects.get(pk=log_id).site, self.site)
