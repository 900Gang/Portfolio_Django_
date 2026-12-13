"""
Tests for the contact form's spam flagging (portfolio.spam): flagged messages
are saved and marked rather than refused, and send no email alert.
"""
import time
from unittest import mock

from django.contrib.messages import get_messages
from django.core import signing
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from . import spam
from .models import ContactMessage

GENUINE = {
    "name": "Priya Recruiter",
    "email": "priya@example.com",
    "subject": "AI internship",
    "message": "We'd like to talk about a role on our applied AI team.",
}


def aged_token(seconds):
    return spam.new_token(time.time() - seconds)


class AssessTest(SimpleTestCase):
    def assess(self, **fields):
        data = {**GENUINE, "started": aged_token(60), **fields}
        return spam.assess(data)

    def test_a_normal_message_passes(self):
        self.assertEqual(self.assess(), "")

    def test_no_token_is_flagged(self):
        self.assertIn("without loading the form", self.assess(started=""))

    def test_a_forged_token_is_flagged(self):
        forged = signing.dumps(int(time.time()) - 60, salt="some-other-salt")
        self.assertIn("altered", self.assess(started=forged))
        self.assertIn("altered", self.assess(started="not-a-token"))

    def test_sending_within_seconds_of_loading_is_flagged(self):
        self.assertIn("seconds after the page loaded", self.assess(started=aged_token(1)))

    def test_a_long_session_is_fine_but_a_replayed_token_is_not(self):
        self.assertEqual(self.assess(started=aged_token(60 * 60)), "")
        self.assertIn("two days", self.assess(started=aged_token(3 * 24 * 60 * 60)))

    def test_the_price_spam_seen_in_december_is_flagged(self):
        # The shapes that reached the inbox on Dec 13, 2026.
        self.assertIn("prices", self.assess(
            subject="Aloha, i write about your the price for reseller",
            message="Aloha, makemake wau eʻike i kāu kumukūʻai.",
        ))
        self.assertIn("prices", self.assess(
            subject="Hi, i wrote about your prices",
            message="Γεια σου, ήθελα να μάθω την τιμή σας.",
        ))

    def test_a_longer_message_that_mentions_price_passes(self):
        message = (
            "Hi Anand, I run a small design studio and saw your portfolio. "
            "We're planning a client dashboard with an LLM assistant and would "
            "like to understand your availability, rough timeline and price for "
            "a four-week freelance engagement. Could we set up a call next week?"
        )
        self.assertGreater(len(message), spam.SHORT_MESSAGE_CHARS)
        self.assertEqual(self.assess(subject="Freelance project", message=message), "")

    def test_a_word_containing_price_is_not_matched(self):
        self.assertEqual(self.assess(message="Your work is priceless, can we talk?"), "")

    def test_link_heavy_messages_are_flagged(self):
        two = "See https://a.example and https://b.example for the role."
        self.assertEqual(self.assess(message=two), "")
        three = two + " Also http://c.example"
        self.assertIn("links", self.assess(message=three))


@override_settings(RESEND_API_KEY="re_test_key")
class ContactSpamFlowTest(TestCase):
    def post(self, **fields):
        with mock.patch("portfolio.notifications._post") as alert:
            response = self.client.post(reverse("portfolio:home"), {**GENUINE, **fields})
        return response, alert

    def test_the_page_carries_a_valid_hidden_token(self):
        html = self.client.get(reverse("portfolio:home")).content.decode()
        self.assertIn('type="hidden" name="started"', html)
        start = html.index('name="started" value="') + len('name="started" value="')
        token = html[start:html.index('"', start)]
        self.assertAlmostEqual(signing.loads(token, salt=spam.TOKEN_SALT), time.time(), delta=5)

    def test_a_genuine_message_is_saved_and_emailed(self):
        response, alert = self.post(started=aged_token(30))
        self.assertEqual(response.status_code, 302)
        alert.assert_called_once()
        message = ContactMessage.objects.get()
        self.assertFalse(message.is_spam)
        self.assertEqual(message.spam_reason, "")

    def test_flagged_spam_is_kept_and_marked_but_not_emailed(self):
        response, alert = self.post(
            started=aged_token(1), subject="Hi, i wrote about your prices", message="Hola, quería saber su precio."
        )
        alert.assert_not_called()
        message = ContactMessage.objects.get()
        self.assertTrue(message.is_spam)
        self.assertIn("seconds after the page loaded", message.spam_reason)
        # The sender sees exactly what a real visitor sees.
        self.assertEqual(response.status_code, 302)
        self.assertIn(
            "Your message has been sent successfully.",
            [str(m) for m in get_messages(response.wsgi_request)],
        )

    def test_a_re_rendered_form_keeps_the_original_load_time(self):
        token = aged_token(30)
        response, _ = self.post(started=token, email="not-an-email")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'value="{token}"')

    def test_spam_is_filterable_and_reviewable_in_the_admin(self):
        from django.contrib import admin

        model_admin = admin.site._registry[ContactMessage]
        self.assertIn("is_spam", model_admin.list_filter)
        self.assertIn("is_spam", model_admin.list_editable)
        self.assertIn("spam_reason", model_admin.readonly_fields)
