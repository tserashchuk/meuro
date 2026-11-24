from django.db.models import Count
from django.urls import reverse

from privod.models import Category, Manufacturer, Product, Producttag, Punkt

PHONE = '+7 (906) 517-27-77'
PHONE_HREF = 'tel:+79065172777'
PHONE_DIGITS = '79065172777'
PHONE_ALT = ['+7 (903) 840-06-69']
EMAIL = 'ep-tl@yandex.ru'
ADDRESS = 'Офисы в Туле и Смоленске'
UNP = ''
BRAND = 'ЕвроМеханика'


# Порядок в шторке «Каталог»: сверху вниз в первой колонке, дальше — остальные по числу моделей.
_MENU_FRONT = (
    'сhervyachnie_reduktori',
    'tsilindr_soosn_reduktori',
    'konichesko-tsilindricheskie_reductori',
    'tsilindr_ploski_reductori',
    'planetarnie_reductori',
    'industrial_reductori',
    'electrodvig',
    'konicheskie_reduktori',
)


def _menu_order(categories):
    by_slug = {category.cat_slug: category for category in categories}
    front = [by_slug[slug] for slug in _MENU_FRONT if slug in by_slug]
    placed = {category.cat_slug for category in front}
    return front + [category for category in categories if category.cat_slug not in placed]


def _is_hot(category):
    name = category.cat_name.lower()
    if 'коническо' in name:
        return False
    return any(hint in name for hint in ('червяч', 'коническ', 'планетар'))


def category_processor(request):
    categories = list(
        Category.objects.annotate(n=Count('product', distinct=True)).order_by('-n', 'cat_name')
    )
    for category in categories:
        category.is_hot = _is_hot(category)

    ordered = _menu_order(categories)
    menu_categories = ordered

    manufacturers = list(
        Manufacturer.objects.annotate(n=Count('product', distinct=True)).order_by('-n', 'manufacturer_name')
    )
    tags = list(
        Producttag.objects.annotate(n=Count('product', distinct=True)).order_by('-n', 'tag_name')
    )
    punkts = [
        punkt for punkt in Punkt.objects.select_related('region')
        if 'минск' not in punkt.punkt_name.lower()
        and 'минск' not in (punkt.punkt_short_desc or '').lower()
        and (punkt.region.region_name or '').lower() != 'беларусь'
    ]
    search_index = []
    for product in Product.objects.prefetch_related('category').order_by('product_name'):
        category = next(iter(product.category.all()), None)
        image = ''
        if product.product_image:
            try:
                image = product.product_image.url
            except ValueError:
                image = ''
        search_index.append({
            'n': product.product_name,
            'c': category.cat_name if category else 'Каталог',
            'u': reverse('product', args=[product.product_slug]),
            'i': image,
        })

    return {
        'catprocessor_base': categories,
        'menu_categories': menu_categories,
        'manufacturers_base': manufacturers,
        'producttags_base': tags,
        'punkts_base': punkts,
        'product_total': Product.objects.count(),
        'own_count': Product.objects.filter(manufacturer=None).count(),
        'search_index': search_index,
        'site_phone': PHONE,
        'site_phone_href': PHONE_HREF,
        'site_messengers': [
            {'name': 'Telegram', 'icon': 'telegram', 'href': f'https://t.me/+{PHONE_DIGITS}'},
            {'name': 'Max', 'icon': 'max', 'href': f'https://max.ru/+{PHONE_DIGITS}'},
            {'name': 'WhatsApp', 'icon': 'whatsapp', 'href': f'https://wa.me/{PHONE_DIGITS}'},
        ],
        'site_phone_alt': PHONE_ALT,
        'site_email': EMAIL,
        'site_address': ADDRESS,
        'site_unp': UNP,
        'site_brand': BRAND,
    }
