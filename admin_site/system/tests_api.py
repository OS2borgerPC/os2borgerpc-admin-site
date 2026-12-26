"""HTTP regression tests for the administration API."""

from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.test import TestCase

from account.models import UserProfile
from system.models import (
    APIKey,
    Batch,
    Configuration,
    ConfigurationEntry,
    EventRuleServer,
    Job,
    PC,
    PCGroup,
    Script,
    SecurityEvent,
    SecurityProblem,
    Site,
)


class AdministrationAPIContractTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.site = Site.objects.create(
            name="API site",
            uid="api-site",
            configuration=Configuration.objects.create(name="api-site-config"),
        )
        cls.other_site = Site.objects.create(
            name="Other site",
            uid="other-site",
            configuration=Configuration.objects.create(name="other-site-config"),
        )
        APIKey.objects.create(site=cls.site, key="api-test-key")
        cls.pc = PC.objects.create(
            name="API PC",
            uid="api-pc",
            site=cls.site,
            configuration=Configuration.objects.create(name="api-pc-config"),
            is_activated=True,
        )
        cls.other_pc = PC.objects.create(
            name="Other PC",
            uid="other-pc",
            site=cls.other_site,
            configuration=Configuration.objects.create(name="other-pc-config"),
            is_activated=True,
        )
        cls.group = PCGroup.objects.create(name="API group", site=cls.site)
        cls.pc.pc_groups.add(cls.group)
        PC.objects.filter(pk=cls.pc.pk).update(
            created=cls.pc.created.replace(microsecond=123000)
        )
        cls.pc.refresh_from_db()
        ConfigurationEntry.objects.create(
            owner_configuration=cls.pc.configuration,
            key="_ip_addresses",
            value="192.0.2.1",
        )
        ConfigurationEntry.objects.create(
            owner_configuration=cls.pc.configuration,
            key="login_counts",
            value="2024-01-01: 2, 2024-01-02: 3",
        )

        script = Script.objects.create(name="API script", site=cls.site)
        batch = Batch.objects.create(name="API batch", site=cls.site, script=script)
        cls.job = Job.objects.create(batch=batch, pc=cls.pc)
        Job.objects.filter(pk=cls.job.pk).update(
            created=cls.job.created.replace(microsecond=123000)
        )
        cls.job.refresh_from_db()
        problem = SecurityProblem.objects.create(
            name="API rule", site=cls.site, security_script=script
        )
        occurred = datetime.combine(date.today(), time(12, 0))
        cls.event = SecurityEvent.objects.create(
            problem=problem,
            pc=cls.pc,
            occurred_time=occurred,
            reported_time=occurred,
            summary="API event",
        )
        other_script = Script.objects.create(name="Other script", site=cls.other_site)
        other_batch = Batch.objects.create(
            name="Other batch", site=cls.other_site, script=other_script
        )
        Job.objects.create(batch=other_batch, pc=cls.other_pc)
        other_problem = SecurityProblem.objects.create(
            name="Other rule", site=cls.other_site, security_script=other_script
        )
        SecurityEvent.objects.create(
            problem=other_problem,
            pc=cls.other_pc,
            occurred_time=occurred,
            reported_time=occurred,
            summary="Other event",
        )

    def setUp(self):
        self.client.defaults["HTTP_AUTHORIZATION"] = "Bearer api-test-key"

    def test_computers_returns_site_scoped_model_fields(self):
        """The computer list preserves its fields, relations and resolved IP addresses."""
        response = self.client.get("/api/system/computers")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [
                {
                    "id": self.pc.id,
                    "uid": "api-pc",
                    "name": "API PC",
                    "location": "",
                    "last_seen": None,
                    "is_activated": True,
                    "created": self.pc.created.isoformat(timespec="milliseconds"),
                    "pc_groups": [self.group.id],
                    "configuration": self.pc.configuration_id,
                    "ip_addresses": "192.0.2.1",
                }
            ],
        )

    def test_computer_without_optional_configuration(self):
        """A computer without groups or IP addresses still serializes correctly."""
        pc = PC.objects.create(
            name="Unconfigured PC",
            uid="unconfigured-pc",
            site=self.site,
            configuration=Configuration.objects.create(name="unconfigured-pc-config"),
        )
        response = self.client.get("/api/system/computers")
        self.assertEqual(response.status_code, 200)
        computer = next(item for item in response.json() if item["id"] == pc.id)
        self.assertEqual(computer["pc_groups"], [])
        self.assertEqual(computer["ip_addresses"], "")
        self.assertIsNone(computer["last_seen"])

    def test_events_returns_paginated_resolved_fields(self):
        """Events include the pagination envelope and resolved rule and PC details."""
        response = self.client.get("/api/system/events")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "count": 1,
                "items": [
                    {
                        "id": self.event.id,
                        "occurred_time": self.event.occurred_time.isoformat(),
                        "pc": self.pc.id,
                        "summary": "API event",
                        "status": SecurityEvent.NEW,
                        "assigned_user": None,
                        "note": "",
                        "monitoring_rule": "API rule",
                        "level": self.event.problem.level,
                        "pc_name": "API PC",
                    }
                ],
            },
        )

    def test_events_resolves_server_monitoring_rules(self):
        """Events from server rules include their rule name and level."""
        rule = EventRuleServer.objects.create(
            name="Offline rule",
            site=self.site,
            monitor_period_start=time(0, 0),
            monitor_period_end=time(23, 59),
        )
        event = SecurityEvent.objects.create(
            event_rule_server=rule,
            pc=self.pc,
            occurred_time=datetime.combine(date.today(), time(12, 0)),
            reported_time=datetime.combine(date.today(), time(12, 0)),
            summary="Offline",
        )
        response = self.client.get("/api/system/events")
        self.assertEqual(response.status_code, 200)
        item = next(item for item in response.json()["items"] if item["id"] == event.id)
        self.assertEqual(item["monitoring_rule"], rule.name)
        self.assertEqual(item["level"], rule.level)
        self.assertEqual(item["pc_name"], self.pc.name)

    def test_configuration_returns_entries_only_for_the_authorized_site(self):
        """Configuration entries are returned for this site's computers only."""
        url = f"/api/system/configuration/{self.pc.configuration_id}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [
                {"key": "_ip_addresses", "value": "192.0.2.1"},
                {"key": "login_counts", "value": "2024-01-01: 2, 2024-01-02: 3"},
            ],
        )
        response = self.client.get(
            f"/api/system/configuration/{self.other_pc.configuration_id}"
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_computer_login_counts_filter_by_date(self):
        """The all-computers endpoint filters login counts without changing its shape."""
        response = self.client.get(
            "/api/system/computers/logins-per-day",
            {"from_date": "2024-01-02", "to_date": "2024-01-02"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [{"pc_name": "API PC", "logins_per_day": "2024-01-02: 3"}],
        )

    def test_single_computer_login_counts_and_missing_pc(self):
        """A computer's login counts are scoped to the authorized site."""
        response = self.client.get(
            f"/api/system/computers/{self.pc.id}/logins-per-day"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"pc_name": "API PC", "logins_per_day": "2024-01-01: 2, 2024-01-02: 3"},
        )
        response = self.client.get(
            f"/api/system/computers/{self.other_pc.id}/logins-per-day"
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_empty_login_counts(self):
        """Empty login counts retain the single-PC and all-PC response statuses."""
        ConfigurationEntry.objects.filter(
            owner_configuration=self.pc.configuration, key="login_counts"
        ).delete()
        response = self.client.get(
            f"/api/system/computers/{self.pc.id}/logins-per-day"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"pc_name": "API PC", "logins_per_day": ""})
        response = self.client.get("/api/system/computers/logins-per-day")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")

    def test_jobs_returns_paginated_model_and_resolved_fields(self):
        """Jobs include pagination, nullable timestamps and the computer name."""
        response = self.client.get("/api/system/jobs")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "count": 1,
                "items": [
                    {
                        "id": self.job.id,
                        "status": Job.NEW,
                        "created": self.job.created.isoformat(timespec="milliseconds"),
                        "started": None,
                        "finished": None,
                        "pc": self.pc.id,
                        "pc_name": "API PC",
                    }
                ],
            },
        )

    def test_job_pagination(self):
        """Pagination keeps the full count while applying limit and offset."""
        newer = Job.objects.create(batch=self.job.batch, pc=self.pc)
        response = self.client.get("/api/system/jobs", {"limit": 1, "offset": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)
        self.assertEqual([item["id"] for item in response.json()["items"]], [self.job.id])
        self.assertGreater(newer.id, self.job.id)

    def test_authentication_requires_a_valid_key(self):
        """Missing and invalid bearer tokens cannot access the API."""
        for authorization in ("", "Bearer invalid"):
            with self.subTest(authorization=authorization):
                response = self.client.get(
                    "/api/system/computers", HTTP_AUTHORIZATION=authorization
                )
                self.assertEqual(response.status_code, 401)

    def test_invalid_date_ranges_return_validation_errors(self):
        """Invalid date ranges are reported as client errors."""
        future = (date.today() + timedelta(days=1)).isoformat()
        for url, params, message in (
            (
                "/api/system/events",
                {"from_date": "2024-01-02", "to_date": "2024-01-01"},
                "from_date is after to_date",
            ),
            ("/api/system/jobs", {"to_date": future}, "to_date is in the future"),
        ):
            with self.subTest(url=url):
                response = self.client.get(url, params)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {"detail": message})

    def test_invalid_date_input_returns_validation_error(self):
        """An invalid date query is rejected rather than processed."""
        response = self.client.get("/api/system/events", {"from_date": "not-a-date"})
        self.assertEqual(response.status_code, 422)
        self.assertIsInstance(response.json()["detail"], list)
        self.assertEqual(response.json()["detail"][0]["loc"], ["query", "from_date"])

    def test_openapi_schema_lists_all_six_endpoints(self):
        """An authenticated user can retrieve the API's documented endpoints."""
        user = User.objects.create_user(username="api-docs-user")
        UserProfile.objects.create(user=user)
        self.client.force_login(user)
        response = self.client.get("/api/openapi.json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.json()["paths"]),
            {
                "/api/system/computers",
                "/api/system/events",
                "/api/system/configuration/{configuration_id}",
                "/api/system/computers/logins-per-day",
                "/api/system/computers/{pc_id}/logins-per-day",
                "/api/system/jobs",
            },
        )
