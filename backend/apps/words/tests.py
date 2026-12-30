from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.users.models import UserSettings

from .models import UserWord, Word
from .services import get_session_words

LEVELS = ["A1", "A2", "B1", "B2", "C1"]


class SessionLevelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("u@example.com", "x12345678")
        self.settings = UserSettings.objects.create(user=self.user, level="A1", set_size=32)
        for level in LEVELS:
            for i in range(20):
                Word.objects.create(english=f"{level}-{i}", turkish=["x"], level=level)

    def session_levels(self, level):
        self.settings.level = level
        self.settings.save()
        words = get_session_words(self.user)
        self.assertEqual(len(words), 32)
        self.assertEqual(len({w.id for w in words}), 32)
        return {w.level for w in words}

    def test_new_words_are_at_most_one_level_above(self):
        for i, level in enumerate(LEVELS):
            with self.subTest(level=level):
                self.assertLessEqual(self.session_levels(level), set(LEVELS[: i + 2]))

    def test_seen_words_above_the_limit_are_excluded(self):
        for score in (0, 3, 7):
            UserWord.objects.all().delete()
            for word in Word.objects.filter(level__in=["B1", "C1"]):
                UserWord.objects.create(user=self.user, word=word, score=score)
            with self.subTest(score=score):
                self.assertLessEqual(self.session_levels("A1"), {"A1", "A2"})

    def test_unknown_words_vary_between_sessions(self):
        unknown_ids = set()
        for word in Word.objects.filter(level__in=["A1", "A2"])[:30]:
            UserWord.objects.create(user=self.user, word=word, score=0)
            unknown_ids.add(word.id)
        picks = {
            frozenset(unknown_ids & {w.id for w in get_session_words(self.user)})
            for _ in range(5)
        }
        self.assertGreater(len(picks), 1)

    def test_mastered_words_fill_the_set_when_new_words_run_out(self):
        for word in Word.objects.filter(level__in=["A1", "A2"]):
            UserWord.objects.create(user=self.user, word=word, score=10)
        self.assertLessEqual(self.session_levels("A1"), {"A1", "A2"})
