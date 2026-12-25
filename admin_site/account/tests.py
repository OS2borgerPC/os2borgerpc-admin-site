from base64 import b32decode

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from account.models import UserProfile
from system.models import Configuration, Site


class TwoFactorLoginTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(username="otp-user", password="test-password")
        self.device = TOTPDevice.objects.create(user=user, name="default", confirmed=True)

    def start_login(self):
        response = self.client.get("/accounts/login/")
        self.assertContains(response, 'name="login_view-current_step"')
        response = self.client.post(
            "/accounts/login/",
            {
                "login_view-current_step": "auth",
                "auth-username": "otp-user",
                "auth-password": "test-password",
            },
        )
        self.assertContains(response, 'name="token-otp_token"')
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_valid_token_completes_two_factor_login(self):
        """A valid token completes login after password authentication."""
        self.start_login()
        token = totp(
            self.device.bin_key,
            step=self.device.step,
            t0=self.device.t0,
            digits=self.device.digits,
            drift=self.device.drift,
        )
        response = self.client.post(
            "/accounts/login/",
            {
                "login_view-current_step": "token",
                "token-otp_token": f"{token:0{self.device.digits}d}",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["_auth_user_id"], str(self.device.user_id))
        self.assertEqual(
            self.client.session[DEVICE_ID_SESSION_KEY], self.device.persistent_id
        )

    def test_invalid_token_does_not_log_in(self):
        """An invalid token must not create an authenticated session."""
        self.start_login()
        response = self.client.post(
            "/accounts/login/",
            {"login_view-current_step": "token", "token-otp_token": "invalid"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)


class TwoFactorSetupTests(TestCase):
    def test_authenticator_setup_confirms_device(self):
        """Setup saves a confirmed device and marks the session as verified."""
        user = User.objects.create_superuser("setup-user", password="test-password")
        UserProfile.objects.create(user=user)
        config = Configuration.objects.create(name="setup-site")
        site = Site.objects.create(
            name="Setup site", uid="setup-site", configuration=config
        )
        self.client.force_login(user)
        url = reverse(
            "admin_otp_setup", kwargs={"slug": site.uid, "username": user.username}
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        wizard = response.context["wizard"]
        self.assertEqual(wizard["steps"].current, "welcome")
        prefix = wizard["management_form"].prefix
        response = self.client.post(url, {f"{prefix}-current_step": "welcome"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["wizard"]["steps"].current, "generator")
        self.assertContains(response, 'name="generator-token"')

        key = b32decode(self.client.session["django_two_factor-qr_secret_key"])
        response = self.client.post(
            url,
            {f"{prefix}-current_step": "generator", "generator-token": str(totp(key))},
        )
        self.assertRedirects(
            response,
            reverse(
                "admin_otp_setup_complete",
                kwargs={"slug": site.uid, "username": user.username},
            ),
            fetch_redirect_response=False,
        )
        device = TOTPDevice.objects.get(user=user, confirmed=True)
        self.assertEqual(self.client.session[DEVICE_ID_SESSION_KEY], device.persistent_id)
