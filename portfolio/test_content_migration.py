import importlib
from types import SimpleNamespace

from django.apps import apps
from django.test import TestCase

from .models import Certification, Education, JourneyEntry


class ContentMigrationTest(TestCase):
    def test_replaces_the_internship_and_leaves_other_entries_alone(self):
        internship = JourneyEntry.objects.create(
            date="2026-09-01", title="Artificial Intelligence Intern at Yangtso Four Labs", description="Joined.",
        )
        other = JourneyEntry.objects.create(date="2026-05-31", title="Graduated", description="Done.")
        migration = importlib.import_module("portfolio.migrations.0008_internship_reward360")
        migration.rename_internship(apps, SimpleNamespace(connection=SimpleNamespace(alias="default")))
        internship.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(internship.title, "AI Engineer Intern at Reward360")
        self.assertIn("Reward360 in Bengaluru", internship.description)
        self.assertEqual((other.title, other.description), ("Graduated", "Done."))

    def test_simplifies_cgpa_without_losing_coursework(self):
        education = Education.objects.create(
            institution="College of Engineering, Muttathara",
            degree="B.Tech",
            start_date="2022-09-01",
            end_date="2026-05-31",
            description="CGPA: 6.84/10.0 — no current backlogs.\n\nRelevant Coursework: DBMS",
        )
        migration = importlib.import_module("portfolio.migrations.0006_simplify_cgpa")
        migration.simplify_cgpa(apps, SimpleNamespace(connection=SimpleNamespace(alias="default")))
        education.refresh_from_db()
        self.assertEqual(education.description, "CGPA: 6.84\n\nRelevant Coursework: DBMS")

    def test_corrects_existing_seeded_content_without_touching_unrelated_records(self):
        education = Education.objects.create(
            institution="College of Engineering, Muttathara",
            degree="B.Tech",
            start_date="2022-09-01",
            end_date="2026-05-31",
            description="CGPA: 6.82/10.0 — no current backlogs.\n\nCoursework",
        )
        school = Education.objects.create(
            institution="Sree Narayana Public School",
            degree="Class X",
            start_date="2017-06-01",
            end_date="2018-04-30",
            description="CGPA: 8.2",
        )
        journey = JourneyEntry.objects.create(
            date="2026-05-31",
            title="Graduated B.Tech in Computer Science Engineering",
            description="Completed with a CGPA of 6.82/10.0 and no backlogs.",
        )
        cert = Certification.objects.create(name="Basic to Advanced SQL", issuer="LinkedIn")
        unrelated = Certification.objects.create(name="Other", issuer="LinkedIn")
        migration = importlib.import_module("portfolio.migrations.0005_correct_portfolio_details")
        migration.correct_details(apps, SimpleNamespace(connection=SimpleNamespace(alias="default")))
        for item in (education, school, journey, cert, unrelated):
            item.refresh_from_db()
        self.assertIn("CGPA: 6.84/10.0", education.description)
        self.assertIn("Coursework", education.description)
        self.assertEqual(school.description, "Percentage: 82%")
        self.assertIn("CGPA of 6.84/10.0", journey.description)
        self.assertEqual(cert.issuer, "SkillNation")
        self.assertEqual(unrelated.issuer, "LinkedIn")

    def test_does_not_duplicate_an_already_corrected_certification(self):
        Certification.objects.create(name="Basic to Advanced SQL", issuer="SkillNation")
        old = Certification.objects.create(name="Basic to Advanced SQL", issuer="LinkedIn")
        migration = importlib.import_module("portfolio.migrations.0005_correct_portfolio_details")
        migration.correct_details(apps, SimpleNamespace(connection=SimpleNamespace(alias="default")))
        old.refresh_from_db()
        self.assertEqual(old.issuer, "LinkedIn")
