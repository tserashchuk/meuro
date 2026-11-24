import json
import re

from django import template

register = template.Library()


@register.filter
def plain(value, limit=160):
    """Одна строка для title/description: без переносов и не длиннее лимита."""
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 160
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(' ', 1)[0].rstrip(' ,.;:—-')
    return (cut or text[:limit]).rstrip() + '…'


@register.filter
def json_str(value):
    """Строка в кавычках для JSON-LD. Экранирование доделывает автоэкранирование шаблона."""
    text = re.sub(r'\s+', ' ', str(value or '')).strip()
    return json.dumps(text, ensure_ascii=False)


@register.filter
def ru_plural(value, forms):
    """forms = «модель,модели,моделей»."""
    try:
        n = abs(int(value))
    except (TypeError, ValueError):
        return ''
    one, few, many = [part.strip() for part in str(forms).split(',')]
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return few
    return many


@register.filter
def has_blocks(value):
    return isinstance(value, dict) and bool(value.get('blocks'))


@register.filter
def join_attr(queryset, attr):
    parts = []
    for obj in queryset:
        parts.append(str(getattr(obj, attr)))
    return '|'.join(parts)
