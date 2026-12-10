from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Article, Question


class AcademyFixtureTests(TestCase):
    def test_fixture_counts(self):
        call_command("loaddata", "academy", verbosity=0)
        self.assertEqual(Article.objects.filter(is_published=True).count(), 6)
        self.assertGreaterEqual(Question.objects.count(), 10)
        self.assertLessEqual(Question.objects.count(), 15)


class AcademyApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("loaddata", "academy", verbosity=0)

    def setUp(self):
        self.client = APIClient()

    def test_public_article_hides_unpublished(self):
        Article.objects.create(
            title="Чернетка",
            slug="draft",
            summary="Не для гостей",
            body="Приховано",
            is_published=False,
        )
        response = self.client.get("/api/academy/articles/")
        self.assertEqual(response.status_code, 200)
        slugs = [item["slug"] for item in response.data]
        self.assertIn("shcho-take-fishynh", slugs)
        self.assertNotIn("draft", slugs)
        hidden = self.client.get("/api/academy/articles/draft/")
        self.assertEqual(hidden.status_code, 404)

    def test_quiz_does_not_leak_the_answer_key(self):
        response = self.client.get("/api/academy/quizzes/1/")
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.data["questions"]), 1)
        for question in response.data["questions"]:
            self.assertNotIn("correct_index", question)
            self.assertNotIn("explanation", question)

    def test_submit_scores_and_stores_nothing(self):
        questions = list(Question.objects.filter(quiz_id=1))
        answers = {str(question.id): question.correct_index for question in questions}
        wrong_id = str(questions[0].id)
        answers[wrong_id] = 0 if questions[0].correct_index != 0 else 1
        before = Question.objects.count()

        response = self.client.post(
            "/api/academy/quizzes/1/submit/",
            {"answers": answers},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total"], len(questions))
        self.assertEqual(response.data["score"], len(questions) - 1)
        self.assertEqual(Question.objects.count(), before)
        missed = next(item for item in response.data["details"] if item["question_id"] == questions[0].id)
        self.assertFalse(missed["correct"])
        self.assertEqual(missed["correct_index"], questions[0].correct_index)
        self.assertTrue(missed["explanation"])
