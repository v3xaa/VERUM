from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Article, Question, Quiz


class ArticleList(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        articles = Article.objects.filter(is_published=True).order_by("-created_at", "id")
        return Response(
            [
                {"slug": article.slug, "title": article.title, "summary": article.summary}
                for article in articles
            ]
        )


class ArticleDetail(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, slug):
        article = get_object_or_404(Article, slug=slug, is_published=True)
        quizzes = [
            {"id": quiz.id, "title": quiz.title, "description": quiz.description}
            for quiz in article.quizzes.all()
        ]
        return Response(
            {
                "title": article.title,
                "body": article.body,
                "quizzes": quizzes,
            }
        )


class QuizList(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            [
                {"id": quiz.id, "title": quiz.title, "description": quiz.description}
                for quiz in Quiz.objects.all()
            ]
        )


class QuizDetail(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, quiz_id):
        quiz = get_object_or_404(Quiz, pk=quiz_id)
        questions = []
        for question in quiz.questions.all():
            questions.append(
                {
                    "id": question.id,
                    "text": question.text,
                    "options": question.options,
                }
            )
        return Response(
            {
                "id": quiz.id,
                "title": quiz.title,
                "description": quiz.description,
                "questions": questions,
            }
        )


def _same_site(request) -> bool:
    site = request.META.get("HTTP_SEC_FETCH_SITE")
    return not site or site in ("same-origin", "none")


@method_decorator(csrf_exempt, name="dispatch")
class QuizSubmit(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, quiz_id):
        if not _same_site(request):
            return Response({"detail": "Запит відхилено."}, status=403)
        quiz = get_object_or_404(Quiz, pk=quiz_id)
        raw_answers = request.data.get("answers", {})
        if not isinstance(raw_answers, dict):
            return Response({"detail": "Поле answers має бути об’єктом."}, status=400)

        details = []
        score = 0
        questions = list(quiz.questions.all())
        for question in questions:
            chosen = raw_answers.get(str(question.id), raw_answers.get(question.id))
            correct = _is_chosen_correct(question, chosen)
            if correct:
                score += 1
            details.append(
                {
                    "question_id": question.id,
                    "correct": correct,
                    "correct_index": question.correct_index,
                    "explanation": question.explanation,
                }
            )
        return Response({"score": score, "total": len(questions), "details": details})


def _is_chosen_correct(question: Question, chosen) -> bool:
    if isinstance(chosen, bool) or not isinstance(chosen, int):
        return False
    if chosen < 0 or chosen >= len(question.options):
        return False
    return chosen == question.correct_index
