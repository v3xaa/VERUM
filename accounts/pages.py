from django.template.loader import select_template
from django.views.generic import TemplateView


def part_a_base():
    return select_template(("base.html", "a/local_base.html")).template.name


class PartATemplateView(TemplateView):
    def get_context_data(self, **kwargs):
        return super().get_context_data(part_a_base=part_a_base(), **kwargs)
