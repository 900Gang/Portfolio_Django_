"""
Tests for the editorial noir redesign
(docs/superpowers/specs/2026-10-06-portfolio-redesign-design.md).

They pin what the new design relies on that the older suites do not cover:
navigation off the home page, the hero, the ticker, the new sections,
motion safety and the image tooling.
"""
import importlib.util
import io
import os
import re
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils.html import strip_tags
from PIL import Image

from .content import ABOUT_PARAGRAPHS
from .models import Certification, JourneyEntry, Project, Skill, SkillCategory, SkillStatus

BASE_DIR = Path(settings.BASE_DIR)


def home_html(client):
    return client.get(reverse("portfolio:home")).content.decode()


class ChromeTest(TestCase):
    """Navigation, header and footer shared by every page."""

    def test_default_location_appears_in_contact_and_assistant_profile(self):
        from .chatbot import build_profile

        with patch.dict(os.environ, {"DEBUG": "True"}, clear=True):
            with patch("portfolio_project.env.load_dotenv"):
                spec = importlib.util.spec_from_file_location(
                    "portfolio_project.location_test_settings",
                    BASE_DIR / "portfolio_project" / "settings.py",
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                location = module.SITE_LOCATION
        self.assertEqual(location, "Bengaluru, Karnataka, India")
        with override_settings(SITE_LOCATION=location):
            self.assertIn(
                f'<span class="contact-channel-value">{location}</span>',
                home_html(self.client),
            )
            profile = build_profile()
        self.assertIn(f"Location: {location}", profile)
        self.assertNotIn("based in Kerala", profile)

    @override_settings(SITE_ROLE="AI Developer", SITE_LOCATION="Example location")
    def test_footer_tagline_shows_only_the_role(self):
        from .chatbot import build_profile

        html = home_html(self.client)
        self.assertIn('<p class="footer-tagline">AI Developer</p>', html)
        self.assertIn('<span class="contact-channel-value">Example location</span>', html)
        self.assertIn("Location: Example location", build_profile())

    def test_nav_links_on_home_stay_on_the_page(self):
        hrefs = re.findall(r'href="([^"]*)" class="nav-link"', home_html(self.client))
        self.assertTrue(hrefs, "no nav links found")
        for href in hrefs:
            with self.subTest(href=href):
                self.assertRegex(href, r"^#[a-z-]+$")

    def test_nav_links_on_other_pages_lead_back_to_home_sections(self):
        project = Project.objects.create(title="P", short_description="d")
        html = self.client.get(project.get_absolute_url()).content.decode()
        hrefs = re.findall(r'href="([^"]*)" class="nav-link"', html)
        self.assertTrue(hrefs, "no nav links found")
        for href in hrefs:
            with self.subTest(href=href):
                self.assertRegex(href, r"^/#[a-z-]+$")

    def test_nav_links_on_the_404_page_lead_back_home_too(self):
        html = self.client.get("/projects/no-such-project/").content.decode()
        hrefs = re.findall(r'href="([^"]*)" class="nav-link"', html)
        self.assertTrue(hrefs, "no nav links found")
        for href in hrefs:
            with self.subTest(href=href):
                self.assertRegex(href, r"^/#[a-z-]+$")

    def test_header_is_transparent_only_over_a_stage_hero(self):
        self.assertIn('<body class="has-stage-hero">', home_html(self.client))
        missing = self.client.get("/projects/no-such-project/").content.decode()
        self.assertNotIn("has-stage-hero", missing)

    def test_header_has_a_decorative_progress_indicator(self):
        self.assertIn('<div class="scroll-progress" aria-hidden="true"></div>', home_html(self.client))

    def test_featured_project_has_a_case_study_link_without_external_links(self):
        project = Project.objects.create(
            title="Example project", short_description="A useful tool", featured=True
        )
        html = home_html(self.client)
        self.assertIn('class="project-context-label">Overview</p>', html)
        self.assertIn("A useful tool", html)
        self.assertIn(
            f'href="{project.get_absolute_url()}" class="project-action-link">View case study',
            html,
        )

    def test_nav_starts_with_the_links_and_carries_no_name_or_role(self):
        html = home_html(self.client)
        nav = html[html.index('<nav class="site-navigation"'):html.index("</nav>")]
        self.assertNotIn("nav-logo", nav)
        self.assertNotIn(settings.SITE_ROLE, strip_tags(nav))
        self.assertLess(nav.index("nav-menu"), nav.index("nav-status"))

    def test_hero_goes_from_the_name_straight_to_the_buttons(self):
        html = home_html(self.client)
        intro = html[html.index('<div class="hero-intro"'):html.index('<aside class="hero-aside"')]
        self.assertRegex(intro, r'</h1>\s*<div class="hero-actions">')
        # The big word is then the only mention of the role in the hero, so
        # assistive technology has to be able to read it.
        self.assertRegex(html, rf'<div class="hero-word-wrap">\s*<p class="hero-word">{settings.SITE_ROLE}</p>')

    def test_description_still_reaches_search_engines(self):
        self.assertIn(f'<meta name="description" content="{settings.SITE_DESCRIPTION}">', home_html(self.client))

    def test_availability_links_to_the_contact_section(self):
        self.assertIn('<a href="#contact" class="nav-status">', home_html(self.client))
        missing = self.client.get("/projects/no-such-project/").content.decode()
        self.assertIn('<a href="/#contact" class="nav-status">', missing)

    def test_availability_shows_in_the_nav_only_when_set(self):
        self.assertIn('class="nav-status"', home_html(self.client))
        with override_settings(SITE_AVAILABILITY=""):
            self.assertNotIn('class="nav-status"', home_html(self.client))

    def test_mobile_menu_has_visible_label_and_matching_breakpoint(self):
        html = home_html(self.client)
        js = (BASE_DIR / "static" / "js" / "navigation.js").read_text()
        css = (BASE_DIR / "static" / "css" / "responsive.css").read_text()
        self.assertIn('class="nav-toggle-label" aria-hidden="true">Menu</span>', html)
        self.assertIn('aria-label="Open navigation menu"', html)
        self.assertIn("'Close navigation menu' : 'Open navigation menu'", js)
        breakpoint = re.search(r"MOBILE_BREAKPOINT = (\d+)", js).group(1)
        self.assertIn(f"@media (max-width: {breakpoint}px)", css)
        self.assertIn("overflow-y: auto", css)


class HandleFilterTest(SimpleTestCase):
    """The label on the hero's detection box, derived from SITE_OWNER."""

    def test_lowercases_and_joins_words_with_underscores(self):
        from .templatetags.portfolio_extras import handle

        self.assertEqual(handle("Anand N"), "anand_n")
        self.assertEqual(handle("  Mary   Ann Lee "), "mary_ann_lee")
        self.assertEqual(handle(""), "")


class PortraitCommandTest(SimpleTestCase):
    """make_portrait exports the hero photo at the widths the template serves."""

    def _source(self, folder, size=(800, 1400)):
        path = Path(folder) / "source.jpg"
        Image.new("RGB", size, (40, 40, 40)).save(path, "JPEG")
        return path

    def test_writes_both_widths_as_webp_keeping_the_aspect_ratio(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self._source(tmp)
            call_command("make_portrait", str(source), "--output-dir", tmp, stdout=io.StringIO())
            for width in (480, 768):
                with self.subTest(width=width):
                    with Image.open(Path(tmp) / f"portrait-{width}.webp") as image:
                        self.assertEqual(image.format, "WEBP")
                        self.assertEqual(image.size, (width, round(1400 * width / 800)))

    def test_missing_source_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(CommandError, "does not exist"):
                call_command(
                    "make_portrait", str(Path(tmp) / "nope.jpg"),
                    "--output-dir", tmp, stdout=io.StringIO(),
                )


class LinkPreviewCommandTest(SimpleTestCase):
    """make_og_image draws the card in the new palette, with an optional headshot."""

    def test_renders_at_open_graph_size_on_the_dark_ground(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "og.png"
            call_command("make_og_image", "--output", str(out), stdout=io.StringIO())
            with Image.open(out) as image:
                self.assertEqual(image.size, (1200, 630))
                self.assertEqual(image.convert("RGB").getpixel((4, 4)), (7, 7, 7))

    def test_places_the_headshot_on_the_right_when_given_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "head.jpg"
            Image.new("RGB", (400, 400), (0, 120, 255)).save(photo, "JPEG", quality=95)
            out = Path(tmp) / "og.png"
            call_command(
                "make_og_image", "--photo", str(photo), "--output", str(out),
                stdout=io.StringIO(),
            )
            with Image.open(out) as image:
                # Right edge of the photo, clear of the detection box.
                red, _green, blue = image.convert("RGB").getpixel((1200 - 72 - 30, 315))
                self.assertGreater(blue, 200)
                self.assertLess(red, 40)

    def test_footer_line_never_runs_into_the_headshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "head.jpg"
            Image.new("RGB", (400, 400), (0, 120, 255)).save(photo, "JPEG", quality=95)
            out = Path(tmp) / "og.png"
            call_command(
                "make_og_image", "--photo", str(photo), "--output", str(out),
                stdout=io.StringIO(),
            )
            with Image.open(out) as image:
                rgb = image.convert("RGB")
                # The photo's left edge, level with the footer text.
                for x in range(662, 720, 3):
                    for y in range(538, 550):
                        red, _green, blue = rgb.getpixel((x, y))
                        self.assertTrue(blue > 200 and red < 40, (x, y, rgb.getpixel((x, y))))

    def test_missing_photo_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(CommandError, "does not exist"):
                call_command(
                    "make_og_image", "--photo", str(Path(tmp) / "nope.jpg"),
                    "--output", str(Path(tmp) / "og.png"), stdout=io.StringIO(),
                )


class HeroTest(TestCase):
    """The first screen: portrait, giant role word, detection box, stats."""

    def _hero(self):
        html = home_html(self.client)
        start = html.index('<section id="home"')
        return html[start:html.index("</section>", start)]

    def test_portrait_files_exist_in_the_static_tree(self):
        """A missing file would make {% static %} raise under the manifest
        storage in production, taking the whole home page down."""
        for width in (480, 768):
            with self.subTest(width=width):
                self.assertTrue((BASE_DIR / "static" / "img" / f"portrait-{width}.webp").is_file())

    def test_portrait_is_responsive_and_loaded_first(self):
        img = re.search(r'<img class="hero-portrait"[^>]*>', self._hero(), re.S).group(0)
        self.assertRegex(img, r'srcset="[^"]*portrait-480\.webp 480w, [^"]*portrait-768\.webp 768w"')
        self.assertIn('fetchpriority="high"', img)
        self.assertIn('width="768" height="1344"', img)
        self.assertNotIn('loading="lazy"', img)
        self.assertIn(f'alt="Portrait of {settings.SITE_OWNER}"', img)

    def test_decorative_layers_are_hidden_from_assistive_tech(self):
        hero = self._hero()
        self.assertIn('class="hero-detect" aria-hidden="true"', hero)

    def test_detection_label_uses_the_owner_handle(self):
        handle = "_".join(settings.SITE_OWNER.lower().split())
        self.assertIn(f"{handle} · ", self._hero())

    def test_one_h1_and_it_is_the_name(self):
        html = home_html(self.client)
        self.assertEqual(html.count("<h1"), 1)
        self.assertIn(f'<h1 class="hero-title">{settings.SITE_OWNER}</h1>', html)

    def test_stats_count_the_objects_the_page_renders(self):
        for i in range(2):
            Project.objects.create(title=f"P{i}", short_description="d", featured=True)
        for i in range(3):
            Skill.objects.create(name=f"S{i}", category=SkillCategory.BACKEND)
        Certification.objects.create(name="C", issuer="I")
        hero = self._hero()
        for value in (2, 3, 1):
            with self.subTest(value=value):
                self.assertIn(f'data-count="{value}">0{value}</dd>', hero)

    def test_a_long_role_cannot_cause_horizontal_scrolling(self):
        css = (BASE_DIR / "static" / "css" / "sections.css").read_text()
        hero_rule = re.search(r"^\.hero \{([^}]*)\}", css, re.M).group(1)
        self.assertIn("overflow: hidden", hero_rule)
        word_rule = re.search(r"^\.hero-word \{([^}]*)\}", css, re.M).group(1)
        self.assertIn("white-space: nowrap", word_rule)
        with override_settings(SITE_ROLE="Machine Learning Engineer"):
            self.assertIn(
                '<p class="hero-word">Machine Learning Engineer</p>', home_html(self.client)
            )

    def test_hero_rules_use_only_stage_colours(self):
        """In the light theme the page turns light but the hero stays dark, so
        hero rules must never use the page's text, ground or accent tokens."""
        css = (BASE_DIR / "static" / "css" / "sections.css").read_text()
        rules = re.findall(r"^(\.hero[^{]*)\{([^}]*)\}", css, re.M)
        self.assertTrue(rules, "no hero rules found")
        for selector, body in rules:
            with self.subTest(selector=selector.strip()):
                self.assertNotRegex(body, r"var\(--color-(text-|accent\)|bg\)|surface|border)")


class TickerTest(TestCase):
    """The red band of technologies under the hero."""

    def test_used_in_projects_come_first_and_the_list_is_capped(self):
        from .templatetags.portfolio_extras import ticker_skills

        skills = [Skill(name=f"L{i}", status=SkillStatus.LEARNING) for i in range(10)]
        skills += [Skill(name=f"U{i}", status=SkillStatus.USED_IN_PROJECTS) for i in range(10)]
        picked = [skill.name for skill in ticker_skills(skills)]
        self.assertEqual(len(picked), 16)
        self.assertEqual(picked[:10], [f"U{i}" for i in range(10)])

    def test_empty_input_gives_an_empty_ticker(self):
        from .templatetags.portfolio_extras import ticker_skills

        self.assertEqual(ticker_skills([]), [])

    def test_second_copy_is_hidden_from_assistive_tech(self):
        Skill.objects.create(
            name="TensorFlow", category=SkillCategory.BACKEND,
            status=SkillStatus.USED_IN_PROJECTS,
        )
        html = home_html(self.client)
        self.assertEqual(html.count('class="ticker-list"'), 2)
        self.assertIn('class="ticker-list" aria-hidden="true"', html)

    def test_no_band_without_skills(self):
        self.assertNotIn('class="ticker"', home_html(self.client))


class AboutAndProjectsTest(TestCase):
    def test_about_shows_every_frame_without_tabs_or_hidden_parts(self):
        html = home_html(self.client)
        about = html[html.index('id="about"'):html.index('id="projects"')]
        self.assertEqual(re.findall(r'class="about-word">(.*?)</h3>', about), ["Now", "Built", "Next"])
        self.assertNotIn(" hidden", about)
        self.assertNotIn('role="tab"', about)
        self.assertNotIn("img/intro-", about)

    def test_about_copy_stays_within_200_words(self):
        self.assertLessEqual(sum(len(p.split()) for p in ABOUT_PARAGRAPHS), 200)

    def test_project_cards_are_numbered_in_order(self):
        for i in range(2):
            Project.objects.create(title=f"P{i}", short_description="d", featured=True, order=i)
        numbers = re.findall(
            r'class="project-number" aria-hidden="true">(\d+)<', home_html(self.client)
        )
        self.assertEqual(numbers, ["01", "02"])

    def test_card_shows_at_most_four_technologies(self):
        project = Project.objects.create(title="Many", short_description="d", featured=True)
        project.technologies.set(
            [Skill.objects.create(name=f"T{i}", category=SkillCategory.BACKEND) for i in range(6)]
        )
        html = home_html(self.client)
        card = html[html.index('class="project-card"'):]
        card = card[: card.index("</article>")]
        self.assertEqual(card.count('class="tech-badge"'), 4)


class ProcessSectionTest(TestCase):
    def test_four_steps_render_in_order(self):
        titles = re.findall(r'class="process-title">(.*?)</h3>', home_html(self.client))
        self.assertEqual(titles, ["Data", "Train", "Evaluate", "Deploy"])

    def test_step_copy_matches_the_spec(self):
        html = home_html(self.client)
        for line in (
            "Collect, clean and label image and sensor data.",
            "Build and train models with TensorFlow and Keras.",
            "Measure accuracy, inspect failure cases, iterate.",
            "Wrap models in Python pipelines and real-time backends.",
        ):
            with self.subTest(line=line):
                self.assertIn(line, html)

    def test_process_is_linked_from_the_nav(self):
        html = home_html(self.client)
        self.assertIn('href="#process" class="nav-link"', html)
        self.assertIn('<section id="process"', html)


class SkillsAndJourneyTest(TestCase):
    def test_skill_status_is_a_dot_plus_text_for_assistive_tech(self):
        Skill.objects.create(
            name="Keras", category=SkillCategory.BACKEND, status=SkillStatus.USED_IN_PROJECTS
        )
        html = home_html(self.client)
        self.assertIn('<span class="skill-dot is-used_in_projects" aria-hidden="true"></span>', html)
        self.assertIn('<span class="visually-hidden">(Used in Projects)</span>', html)

    def test_skill_disclosure_links_only_to_displayed_featured_projects(self):
        skill = Skill.objects.create(
            name="Python", category=SkillCategory.BACKEND, status=SkillStatus.USED_IN_PROJECTS
        )
        featured = Project.objects.create(
            title="Featured", short_description="d", featured=True, order=1
        )
        other = Project.objects.create(title="Not featured", short_description="d")
        featured.technologies.add(skill)
        other.technologies.add(skill)
        html = home_html(self.client)
        section = html[html.index('<section id="skills"'):html.index('</section>', html.index('<section id="skills"'))]
        self.assertIn("1 featured project", strip_tags(section))
        self.assertIn('aria-label="Featured projects using Python"', section)
        self.assertIn(f'href="{featured.get_absolute_url()}"', section)
        self.assertNotIn(f'href="{other.get_absolute_url()}"', section)

    def test_skills_without_featured_projects_remain_static(self):
        Skill.objects.create(name="Solo skill", category=SkillCategory.TOOLS)
        html = home_html(self.client)
        section = html[html.index('<section id="skills"'):html.index('</section>', html.index('<section id="skills"'))]
        self.assertIn("Solo skill", section)
        self.assertNotIn('class="skill-projects"', section)

    def test_featured_projects_beyond_home_page_limit_are_not_linked(self):
        skill = Skill.objects.create(name="Python", category=SkillCategory.BACKEND)
        for index in range(7):
            project = Project.objects.create(
                title=f"Project {index}", short_description="d", featured=True, order=index
            )
            project.technologies.add(skill)
        html = home_html(self.client)
        section = html[html.index('<section id="skills"'):html.index('</section>', html.index('<section id="skills"'))]
        self.assertIn("6 featured projects", strip_tags(section))
        self.assertNotIn("Project 6", section)

    def test_journey_entries_sit_on_a_timeline(self):
        entry = JourneyEntry.objects.create(date="2025-03-01", title="Joined lab", description="More detail about the work.")
        html = home_html(self.client)
        self.assertIn('<ol class="timeline">', html)
        self.assertIn("March 2025", html)
        self.assertIn('<details class="timeline-entry">', html)
        self.assertIn('<summary class="timeline-summary">', html)
        self.assertIn(entry.title, html)
        self.assertIn(entry.description, html)

    def test_journey_disclosure_keeps_the_full_description(self):
        description = " ".join(f"word{i}" for i in range(35))
        JourneyEntry.objects.create(date="2026-03-01", title="A milestone", description=description)
        html = home_html(self.client)
        self.assertIn(description, html)
        self.assertIn('datetime="2026-03-01"', html)

    def test_journey_board_numbers_each_native_disclosure(self):
        JourneyEntry.objects.create(date="2025-03-01", title="First", description="First detail.")
        JourneyEntry.objects.create(date="2026-03-01", title="Second", description="Second detail.")
        html = home_html(self.client)
        section = html[html.index('<section id="journey"'):html.index('</section>', html.index('<section id="journey"'))]
        self.assertIn("Selected milestones / 02", section)
        self.assertIn('aria-hidden="true">Note 01', section)
        self.assertIn('aria-hidden="true">Note 02', section)
        self.assertEqual(section.count('<details class="timeline-entry">'), 2)
        self.assertIn("First detail.", section)
        self.assertIn("Second detail.", section)
        self.assertIn('<li class="timeline-item" data-reveal>', section)
        self.assertIn('My<br>Journey', section)


class CredentialsTest(TestCase):
    def test_quote_card_renders_the_agreed_line(self):
        html = home_html(self.client)
        self.assertIn("The Analytical Engine weaves algebraical patterns", html)
        self.assertIn("Ada Lovelace", html)
        self.assertIn('href="#contact" class="quote-cta"', html)

    def test_certifications_live_inside_the_education_section(self):
        html = home_html(self.client)
        education = html.index('<section id="education"')
        certifications = html.index('id="certifications"')
        contact = html.index('<section id="contact"')
        self.assertLess(education, certifications)
        self.assertLess(certifications, contact)


class ContactTest(TestCase):
    def _contact(self):
        html = home_html(self.client)
        return html[html.index('<section id="contact"'):]

    def test_eyebrow_and_heading(self):
        contact = self._contact()
        self.assertIn("07 — Get In Touch", contact)
        self.assertIn("Let's work", contact)

    def test_channel_icons_are_decorative(self):
        self.assertGreaterEqual(
            self._contact().count('class="icon" viewBox="0 0 24 24" aria-hidden="true"'), 4
        )

    def test_phone_row_only_when_configured(self):
        with override_settings(SITE_PHONE="+91 00000 00000"):
            self.assertIn('href="tel:', self._contact())
        with override_settings(SITE_PHONE=""):
            self.assertNotIn('href="tel:', self._contact())

    def test_phone_hidden_by_default(self):
        self.assertNotIn('href="tel:', self._contact())


class EmptyDatabaseTest(TestCase):
    """A fresh deploy, before seeding, still renders a complete page."""

    def test_every_section_renders_its_empty_state(self):
        response = self.client.get(reverse("portfolio:home"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        for text in (
            "No featured projects yet. Check back soon!",
            "No skills listed.",
            "No education records.",
            "No certifications listed.",
            "No professional skills listed.",
        ):
            with self.subTest(text=text):
                self.assertIn(text, html)
        self.assertNotIn('class="ticker"', html)
        self.assertNotIn('id="journey"', html)
        self.assertEqual(html.count('data-count="0">00</dd>'), 3)


class ProjectPageTest(TestCase):
    def setUp(self):
        self.project = Project.objects.create(
            title="Hematology", short_description="Blood smear classifier."
        )

    def _html(self):
        return self.client.get(self.project.get_absolute_url()).content.decode()

    def test_title_sits_in_the_dark_hero_band(self):
        html = self._html()
        start = html.index('class="project-detail-hero"')
        band = html[start:html.index("</header>", start)]
        self.assertIn('<h1 class="project-detail-title">Hematology</h1>', band)
        self.assertIn('<body class="has-stage-hero">', html)

    def test_back_link_returns_to_the_projects_section(self):
        self.assertIn('href="/#projects" class="project-breadcrumb-link"', self._html())


class ErrorPagesTest(TestCase):
    def test_404_shows_the_code_large(self):
        response = self.client.get("/projects/missing/")
        self.assertContains(response, 'class="error-code"', status_code=404)

    def test_500_uses_the_new_palette(self):
        html = (BASE_DIR / "templates" / "500.html").read_text()
        self.assertIn("#070707", html)
        self.assertIn("Anton", html)


def _strip_keyframes(css):
    """Remove every @keyframes block (balanced braces) from a stylesheet."""
    out, position = [], 0
    while True:
        start = css.find("@keyframes", position)
        if start == -1:
            out.append(css[position:])
            return "".join(out)
        out.append(css[position:start])
        depth, index = 0, css.index("{", start)
        while True:
            if css[index] == "{":
                depth += 1
            elif css[index] == "}":
                depth -= 1
                if depth == 0:
                    break
            index += 1
        position = index + 1


class MotionTest(TestCase):
    """Motion must never cost a visitor content or comfort."""

    def _css(self):
        return (BASE_DIR / "static" / "css" / "motion.css").read_text()

    def test_reduced_motion_switches_animation_off(self):
        css = self._css()
        block = css[css.index("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn("animation-duration: 0.01ms !important", block)
        self.assertIn("animation-delay: 0ms !important", block)
        self.assertIn("transition-duration: 0.01ms !important", block)
        self.assertIn("transition-delay: 0ms !important", block)
        self.assertRegex(block, r"\.motion-ready \[data-reveal\] \{\s*opacity: 1;\s*transform: none;")

    def test_keyboard_focus_immediately_reveals_content(self):
        css = self._css()
        self.assertIn(".motion-ready [data-reveal]:focus-within", css)
        self.assertRegex(css, r"\.motion-ready \[data-reveal\]:focus-within \{\s*transition: none;")

    def test_hidden_states_only_apply_once_motion_is_ready(self):
        """With JavaScript off, or motion.js blocked, nothing may stay hidden."""
        css = _strip_keyframes(self._css())
        hidden = [
            selector
            for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
            if re.search(r"opacity:\s*0\s*;", body)
        ]
        self.assertTrue(hidden, "expected at least one hidden-before-reveal rule")
        for selector in hidden:
            for part in selector.split(","):
                with self.subTest(selector=part.strip()):
                    self.assertIn(".motion-ready", part)

    def test_keyframes_animate_only_transform_and_opacity(self):
        frames = re.findall(
            r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", self._css()
        )
        self.assertTrue(frames, "no keyframes found")
        for name, body in frames:
            with self.subTest(keyframes=name):
                self.assertLessEqual(
                    set(re.findall(r"([a-z-]+)\s*:", body)), {"opacity", "transform"}
                )

    def test_largest_hero_text_paints_on_the_first_frame(self):
        """Chrome never counts an element that first paints at opacity 0 as
        the LCP, so the giant role word rises with transform only; a fade
        there made a late text update the LCP at about 3.4s on mobile."""
        css = self._css()
        frames = dict(re.findall(r"@keyframes\s+([\w-]+)\s*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", css))
        word_rule = re.search(r"\.motion-ready \.hero-word \{([^}]*)\}", css).group(1)
        animation = re.search(r"animation:\s*([\w-]+)", word_rule).group(1)
        self.assertNotIn("opacity", frames[animation])

    def test_motion_flag_is_withdrawn_if_motion_js_never_runs(self):
        theme = (BASE_DIR / "static" / "js" / "theme.js").read_text()
        motion = (BASE_DIR / "static" / "js" / "motion.js").read_text()
        self.assertIn("motion-ready", theme)
        self.assertIn("prefers-reduced-motion: reduce", theme)
        self.assertIn("window.portfolioMotion", theme)
        self.assertIn("window.portfolioMotion = true", motion)

    def _intro(self):
        html = home_html(self.client)
        start = html.index('<div class="intro"')
        return html[start:html.index('<div class="hero-word-wrap"', start)]

    def test_intro_keeps_its_wording(self):
        intro = self._intro()
        words = re.findall(r'intro-word">([^<]+)<', intro)
        self.assertEqual(words, ["FOR", "PASSION", "IS", "MY", "REASON"])
        self.assertIn("FOR PASSION<br>IS MY REASON", intro)

    def test_intro_is_decorative_and_never_blocks_the_page(self):
        self.assertIn('class="intro" aria-hidden="true"', self._intro())
        css = self._css()
        rule = css[css.index(".motion-ready.intro-playing .intro {"):]
        self.assertIn("pointer-events: none", rule[:rule.index("}")])
        reduced = css[css.index("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".motion-ready.intro-playing .intro {\n        display: none;", reduced)

    def test_intro_pictures_exist_and_have_a_recorded_source(self):
        names = set(re.findall(r"img/(intro-[a-z]+)", self._intro()))
        files = {path.stem for path in (BASE_DIR / "static" / "img").glob("intro-*")}
        readme = (BASE_DIR / "README.md").read_text(encoding="utf-8")
        self.assertEqual(names, files)
        for name in names:
            self.assertRegex(readme, rf"`{name}\.webp` \|[^\n]+https://unsplash\.com/photos/")

    def test_intro_plays_once_per_visit(self):
        theme = (BASE_DIR / "static" / "js" / "theme.js").read_text(encoding="utf-8")
        self.assertIn("sessionStorage.getItem(INTRO_KEY)", theme)
        self.assertIn("sessionStorage.setItem(INTRO_KEY", theme)

    def test_journey_cards_pop_in_when_revealed(self):
        css = self._css()
        self.assertIn("@keyframes journey-pop", css)
        self.assertIn(".motion-ready .timeline-item.is-revealed", css)

    def test_header_contents_fill_the_bar_so_they_centre_in_it(self):
        css = (BASE_DIR / "static" / "css" / "components.css").read_text()
        self.assertRegex(css, r"\.site-navigation \{\s*height: 100%;")

    def test_assistant_stays_off_the_hero_text_on_small_screens(self):
        js = (BASE_DIR / "static" / "js" / "chatbot.js").read_text()
        css = (BASE_DIR / "static" / "css" / "chatbot.css").read_text()
        self.assertIn("root.classList.toggle('is-over-hero'", js)
        self.assertRegex(css, r"\.chatbot\.is-over-hero:not\(\.is-open\) \{\s*visibility: hidden;")

    def test_motion_assets_are_wired_into_every_page(self):
        html = home_html(self.client)
        self.assertIn("css/motion.css", html)
        self.assertIn('js/motion.js?v=vision-intro" defer', html)


class FinalReviewFixesTest(TestCase):
    """Findings from the whole-branch review, pinned before they were fixed."""

    def _css(self, name):
        return (BASE_DIR / "static" / "css" / name).read_text()

    def test_focus_ring_on_the_stage_uses_the_stage_red(self):
        """In the light theme the page red is #b3141b, about 1.8:1 on the dark
        stage; focus rings there must use the stage red instead."""
        self.assertRegex(
            self._css("components.css"),
            r":is\(\.site-header, \.hero, \.project-detail-hero\) :focus-visible \{[^}]*"
            r"outline-color: var\(--color-stage-accent\)",
        )

    def test_printing_shows_sections_that_were_never_scrolled_to(self):
        css = self._css("responsive.css")
        block = css[css.index("@media print"):]
        self.assertRegex(block, r"\.motion-ready \[data-reveal\] \{[^}]*opacity: 1 !important")

    def test_ticker_can_be_paused_without_a_mouse(self):
        """WCAG 2.2.2: endless motion needs a way to stop. Tapping or tabbing
        to the band focuses it, and focus pauses it."""
        Skill.objects.create(
            name="Keras", category=SkillCategory.BACKEND, status=SkillStatus.USED_IN_PROJECTS
        )
        self.assertRegex(home_html(self.client), r'<div class="ticker" role="region" tabindex="0"')
        self.assertIn(".ticker:focus-within .ticker-track", self._css("motion.css"))

    def test_open_menu_makes_the_page_behind_it_inert(self):
        js = (BASE_DIR / "static" / "js" / "navigation.js").read_text()
        self.assertIn("inert", js)
        self.assertIn("'main, .site-footer'", js)


class DeferredMinorsTest(TestCase):
    """The four minor findings deferred from the redesign review."""

    def _css(self, name):
        return (BASE_DIR / "static" / "css" / name).read_text()

    # 1. Header with JavaScript off ---------------------------------------
    def test_header_is_only_transparent_when_script_can_make_it_solid(self):
        """Only navigation.js adds .is-stuck, so without it a transparent header
        would sit on top of body copy for the whole page."""
        theme = (BASE_DIR / "static" / "js" / "theme.js").read_text()
        css = self._css("components.css")
        self.assertIn("classList.add('js')", theme)
        self.assertIn(".js .has-stage-hero .site-header:not(.is-stuck) {", css)
        self.assertNotRegex(css, r"(?m)^\.has-stage-hero \.site-header:not\(\.is-stuck\)")

    # 2. Long role word -----------------------------------------------------
    def test_an_overflowing_role_word_is_clipped_evenly_on_both_sides(self):
        """A nowrap line wider than its box ignores text-align: center; flex
        centring splits the overflow between both edges."""
        rule = re.search(r"(?m)^\.hero-word-wrap \{([^}]*)\}", self._css("sections.css")).group(1)
        self.assertIn("display: flex", rule)
        self.assertIn("justify-content: center", rule)

    # 3. Project number and quote wording ---------------------------------
    def test_featured_project_page_shows_its_card_number(self):
        first = Project.objects.create(title="First", short_description="d", featured=True, order=0)
        second = Project.objects.create(title="Second", short_description="d", featured=True, order=1)
        for project, number in ((first, "01"), (second, "02")):
            with self.subTest(project=project.title):
                html = self.client.get(project.get_absolute_url()).content.decode()
                self.assertIn(f'<span class="project-detail-number" aria-hidden="true">{number}</span>', html)

    def test_project_number_matches_the_home_page_card(self):
        Project.objects.create(title="Later", short_description="d", featured=True, order=5)
        target = Project.objects.create(title="Target", short_description="d", featured=True, order=5)
        cards = re.findall(
            r'class="project-number" aria-hidden="true">(\d+)<.*?class="project-title-link">([^<]+)<',
            home_html(self.client), re.S,
        )
        expected = dict((title, number) for number, title in cards)["Target"]
        html = self.client.get(target.get_absolute_url()).content.decode()
        self.assertIn(f'aria-hidden="true">{expected}</span>', html)

    def test_unfeatured_project_page_has_no_number(self):
        project = Project.objects.create(title="Side", short_description="d")
        html = self.client.get(project.get_absolute_url()).content.decode()
        self.assertNotIn("project-detail-number", html)

    def test_quote_link_uses_the_spec_wording(self):
        html = home_html(self.client)
        self.assertIn("Let's create something", html)
        self.assertNotIn("Let's build something", html)

    # 4. Portrait shape ---------------------------------------------------
    def test_make_portrait_warns_when_the_photo_shape_differs(self):
        with tempfile.TemporaryDirectory() as tmp:
            square = Path(tmp) / "square.jpg"
            Image.new("RGB", (800, 800), (40, 40, 40)).save(square, "JPEG")
            err = io.StringIO()
            call_command("make_portrait", str(square), "--output-dir", tmp, stdout=io.StringIO(), stderr=err)
            self.assertIn("4:7", err.getvalue())

    def test_make_portrait_is_quiet_for_the_expected_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            tall = Path(tmp) / "tall.jpg"
            Image.new("RGB", (768, 1344), (40, 40, 40)).save(tall, "JPEG")
            err = io.StringIO()
            call_command("make_portrait", str(tall), "--output-dir", tmp, stdout=io.StringIO(), stderr=err)
            self.assertEqual(err.getvalue(), "")
