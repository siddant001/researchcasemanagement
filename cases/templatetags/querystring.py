"""Template helpers for building query strings with one replaced parameter."""
from django import template
from urllib.parse import urlencode

register = template.Library()


@register.simple_tag(takes_context=True)
def qs_replace(context, **kwargs):
    """Return the current query string with some parameters replaced/removed.

    Usage: {% qs_replace page=3 sort="title" %} — passing None or "" removes.
    """
    request = context.get("request")
    params = {}
    if request is not None:
        params = {k: v for k, v in request.GET.items()}
    for key, value in kwargs.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = str(value)
    return urlencode(params)


@register.simple_tag(takes_context=True)
def qs_drop(context, *keys):
    request = context.get("request")
    params = {k: v for k, v in request.GET.items()} if request is not None else {}
    for key in keys:
        params.pop(key, None)
    return urlencode(params)
