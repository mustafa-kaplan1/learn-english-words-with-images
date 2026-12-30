from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from .ai_grammar_service import check_translation_locally
from .models import GrammarQuestion, GrammarTopic


class LocalCheckTests(SimpleTestCase):
    def assertMatch(self, answer, reference, alternatives=None):
        self.assertIsNotNone(check_translation_locally(answer, reference, alternatives))

    def assertNoMatch(self, answer, reference):
        self.assertIsNone(check_translation_locally(answer, reference))

    def test_one_letter_differences_are_not_auto_correct(self):
        pairs = [
            ("Those books are mine.", "These books are mine."),
            ("I went to go.", "I want to go."),
            ("I love in Ankara.", "I live in Ankara."),
            ("Bu elma.", "Bu alma."),
        ]
        for answer, reference in pairs:
            with self.subTest(answer=answer):
                self.assertNoMatch(answer, reference)

    def test_contractions_match_next_to_punctuation(self):
        pairs = [
            ("No, I can't.", "No, I cannot."),
            ("I can’t!", "I can not."),
            ("Yes, it's.", "Yes, it is."),
            ("I'm a student", "I am a student."),
        ]
        for answer, reference in pairs:
            with self.subTest(answer=answer):
                self.assertMatch(answer, reference)

    def test_possessive_its_is_not_it_is(self):
        self.assertNoMatch("It's color is red.", "Its color is red.")

    def test_case_punctuation_and_turkish_letters(self):
        self.assertMatch("IŞIK AÇIK", "Işık açık.")
        self.assertMatch("ışık açık", "Işık açık.")
        self.assertMatch("istanbul güzel", "İstanbul güzel.")

    def test_alternatives_are_accepted(self):
        self.assertMatch("She is tired.", "He is tired.", ["She is tired."])


class SessionStartTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("u@example.com", "x12345678")
        self.client = APIClient()
        self.client.force_authenticate(user)
        self.topic = GrammarTopic.objects.create(code="A1.01", level="A1", title="t")

    def add_questions(self, count):
        for i in range(count):
            q = GrammarQuestion.objects.create(
                source_lang="tr", target_lang="en",
                question_text=f"soru {i}", reference_translation=f"answer {i}",
            )
            q.topics.add(self.topic)

    def start(self, count):
        return self.client.post(
            "/api/grammar/session/start/",
            {"topic_id": self.topic.id, "question_count": count}, format="json",
        )

    @patch("apps.grammar.views.generate_grammar_questions")
    def test_count_is_limited_to_pool_without_ai(self, generate):
        self.add_questions(5)
        response = self.start(15)
        self.assertEqual(response.data["total_questions"], 5)
        self.assertEqual(self.start(3).data["total_questions"], 3)
        generate.assert_not_called()

    @patch("apps.grammar.views.generate_grammar_questions")
    def test_ai_is_used_only_for_empty_topic(self, generate):
        generate.return_value = [{"question_text": "a", "reference_translation": "b"}]
        self.assertEqual(self.start(5).data["total_questions"], 1)
        generate.assert_called_once()

    def test_topics_report_pool_size(self):
        self.add_questions(5)
        response = self.client.get("/api/grammar/topics/")
        self.assertEqual(response.data[0]["question_total"], 5)
