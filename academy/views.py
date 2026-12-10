from django.shortcuts import render


def home(request):
    return render(request, "b/home.html")


def academy(request):
    return render(request, "b/academy.html")


def article(request, slug):
    return render(request, "b/article.html", {"slug": slug})


def quizzes(request):
    return render(request, "b/quizzes.html")


def quiz(request, quiz_id):
    return render(request, "b/quiz.html", {"quiz_id": quiz_id})
