from django.shortcuts import render


def training(request):
    return render(request, "b/training.html")


def my_results(request):
    return render(request, "b/results.html")
