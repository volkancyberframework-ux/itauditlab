from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .web_sessions import DEADLINE_KEY


class WebSessionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "session-student", email="session@example.test",
            password="local-session-test", is_first_login=False,
        )

    @patch("skool.services.send_telegram")
    def test_successful_logins_notify_once_and_expire_at_fixed_deadline(self, send):
        url = reverse("login")
        credentials = {"email": self.user.email, "password": "local-session-test"}
        self.client.post(url, {"email": self.user.email, "password": "wrong"})
        send.assert_not_called()
        before = timezone.now()
        self.client.post(url, credentials)
        session = self.client.session
        deadline = session[DEADLINE_KEY]
        self.assertAlmostEqual(deadline - before.timestamp(), 86400, delta=5)
        self.assertAlmostEqual(session.get_expiry_date().timestamp(), deadline, delta=1)
        send.assert_called_once()
        self.assertIn(self.user.email, send.call_args.args[0])
        self.client.get(url)
        send.assert_called_once()
        session["arbitrary_activity"] = True
        session.save()
        self.assertEqual(self.client.session[DEADLINE_KEY], deadline)
        self.assertAlmostEqual(self.client.session.get_expiry_date().timestamp(), deadline, delta=1)
        session = self.client.session
        session[DEADLINE_KEY] = (timezone.now() - timedelta(seconds=1)).timestamp()
        session.save()
        response = self.client.get(url)
        self.assertContains(response, 'name="password"')
        self.assertNotIn("_auth_user_id", self.client.session)
        self.client.post(url, credentials)
        self.assertEqual(send.call_count, 2)

    @patch("skool.services.send_telegram", side_effect=RuntimeError("offline"))
    def test_notification_failure_does_not_block_login(self, send):
        self.client.post(reverse("login"), {
            "email": self.user.email, "password": "local-session-test",
        })
        self.assertIn("_auth_user_id", self.client.session)
