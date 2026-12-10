from django.shortcuts import render


def url_checker_page(request):
    return render(request, "b/url_checker.html")
