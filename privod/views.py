import json
import os

from django.conf import settings
from django.contrib.staticfiles.finders import find as find_static
from django.core.mail import EmailMessage
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.views import View

from privod.models import Category, Manufacturer, Product, Producttag, Punkt, Region

_INDUSTRY_PHOTO = {
    'selskoe_hozyaistvo': 'assets/img/hero/industry-agri.jpg',
    'mashinostroenie': 'assets/img/hero/industry-machine.jpg',
    'conveyor': 'assets/img/hero/industry-conveyor.jpg',
    'pishevaya_prom': 'assets/img/hero/industry-food.jpg',
    'tyashelaya_prom': 'assets/img/hero/industry-heavy.jpg',
    'smesiteli': 'assets/img/hero/industry-heavy.jpg',
    'kom_tech': 'assets/img/photo/testimonial-factory.jpg',
    'podem': 'assets/img/hero/industry-lift.jpg',
}
_INDUSTRY_PHOTO_DEFAULT = 'assets/img/photo/testimonial-factory.jpg'


class Home(View):
    def get(self, request):
        featured = list(
            Product.objects.filter(pin_main=True).prefetch_related('category', 'manufacturer')
        )
        if not featured:
            featured = list(
                Product.objects.prefetch_related('category', 'manufacturer')[:12]
            )
        home_categories = order_catalog(list(
            Category.objects.annotate(n=Count('product', distinct=True))
            .prefetch_related('product_set')
            .order_by('-n')
        ))
        for category in home_categories:
            category.hero_src = category_hero_image(category)
        ranked = Producttag.objects.annotate(n=Count('product', distinct=True)).order_by('-n')
        home_industries = list(ranked[:5])
        heavy = ranked.filter(tag_slug='tyashelaya_prom').first()
        if heavy and all(tag.tag_slug != 'tyashelaya_prom' for tag in home_industries):
            home_industries.append(heavy)
        for tag in home_industries:
            photo = _INDUSTRY_PHOTO.get(tag.tag_slug, _INDUSTRY_PHOTO_DEFAULT)
            found = find_static(photo)
            version = int(os.path.getmtime(found)) if found else 0
            tag.photo = f'{static(photo)}?v={version}'
        return render(request, 'index.html', {
            'featured': featured,
            'home_categories': home_categories,
            'home_industries': home_industries,
        })


class Categorys(View):
    def get(self, request):
        products = (
            Product.objects.prefetch_related('category', 'manufacturer', 'product_tag')
            .order_by('product_name')
        )
        return render(request, 'categorys.html', {'products': products})


# Слаги в базе не совпадают с файлами рендеров в static/assets/img/cat/.
_HERO_FILE = {
    'сhervyachnie_reduktori': 'chervyachnie_reduktori',
    'slug2024-07-31 09:17:57.417897': 'drugoe',
    'slug2024-08-16 10:34:16.849814': 'konichesko-cilindricheskie-gidromotor',
}


# Первая страница карусели на главной, дальше — прежний порядок по числу моделей.
_CATALOG_FRONT = (
    'сhervyachnie_reduktori',
    'tsilindr_soosn_reduktori',
    'industrial_reductori',
    'konicheskie_reduktori',
    'slug2024-08-16 10:34:16.849814',
    'konichesko-tsilindricheskie_reductori',
)


def order_catalog(categories):
    by_slug = {category.cat_slug: category for category in categories}
    front = [by_slug[slug] for slug in _CATALOG_FRONT if slug in by_slug]
    placed = {category.cat_slug for category in front}
    return front + [category for category in categories if category.cat_slug not in placed]


def category_hero_image(category):
    """Прозрачный рендер из макета, иначе фото категории из базы."""
    slug = _HERO_FILE.get(category.cat_slug, category.cat_slug)
    rel = f'assets/img/cat/{slug}.png'
    found = find_static(rel)
    if found:
        version = int(os.path.getmtime(found))
        return f'{static(rel)}?v={version}'
    for field in (category.cat_image, category.preview_image):
        name = getattr(field, 'name', '') or ''
        if not name or name == 'placeholder.jpg':
            continue
        try:
            if field.storage.exists(name):
                return field.url
        except Exception:
            continue
    return ''


class Products(View):
    def get(self, request, cat_slug):
        category = get_object_or_404(Category, cat_slug=cat_slug)
        products = list(
            category.product_set.prefetch_related('manufacturer', 'category', 'product_tag')
            .order_by('product_name')
        )
        if 'гидромотор' in category.cat_name.lower():
            products.sort(key=lambda product: (
                0 if '5545' in product.product_name.lower() and 'rt500' in product.product_name.lower() else 1,
                product.product_name,
            ))
        elif 'параллельными валами' in category.cat_name.lower():
            products.sort(key=lambda product: (
                0 if 'параллельными валами серии f' in product.product_name.lower() else 1,
                product.product_name,
            ))
        elif 'червячн' in category.cat_name.lower():
            def worm_rank(product):
                name = product.product_name.lower()
                if name == 'редуктор nmrv червячный':
                    return 0
                if name == 'редуктор sw червячный':
                    return 1
                return 2
            products.sort(key=lambda product: (worm_rank(product), product.product_name))
        makers = (
            Manufacturer.objects.filter(product__category=category)
            .annotate(n=Count('product', filter=Q(product__category=category), distinct=True))
            .distinct()
            .order_by('manufacturer_name')
        )
        category_tags = Producttag.objects.filter(product__category=category).distinct().order_by('tag_name')
        others = list(
            Category.objects.exclude(pk=category.pk)
            .annotate(n=Count('product', distinct=True))
            .order_by('-n')[:4]
        )
        for item in others:
            item.hero_src = category_hero_image(item)
        return render(request, 'products.html', {
            'category': category,
            'products': products,
            'makers': makers,
            'category_tags': category_tags,
            'other_categories': others,
            'hero_image': category_hero_image(category),
        })


def _agri_rank(product):
    """В сельхозподборке эти группы идут первыми, внутри группы — по названию."""
    name = product.product_name.lower()
    cats = ' '.join(category.cat_name.lower() for category in product.category.all())
    if 'коробка передач' in name:
        return 0
    if 'гидромотор' in cats:
        return 1
    if 'балк' in cats:
        return 2
    return 3


def _conveyor_rank(product):
    """Серия F — первой. Затем NMRV, B, Ba и серия K. Вариаторы — в конце списка."""
    name = product.product_name.lower()
    cats = ' '.join(category.cat_name.lower() for category in product.category.all())
    if 'вариатор' in name or 'вариатор' in cats:
        return 6
    if 'параллельными валами серии f' in name:
        return 0
    if name.startswith('редуктор nmrv'):
        return 1
    if name.startswith('редуктор bа'):
        return 3
    if name.startswith('редуктор b '):
        return 2
    if 'серии k' in name or 'серии к' in name:
        return 4
    return 5


def _food_rank(product):
    """В пищевой подборке эти редукторы идут первыми, в заданном порядке."""
    name = product.product_name.lower()
    if name.startswith('редуктор nmrv'):
        return 0
    if name.startswith('редуктор ha '):
        return 2
    if name.startswith('редуктор h '):
        return 1
    if name.startswith('редуктор sw'):
        return 3
    if 'параллельными валами серии f' in name:
        return 4
    if name.startswith('цилиндрический соосный') and 'серии r' in name:
        return 5
    return 6


def _machine_rank(product):
    """NMRV, H, Ha, серия R — сверху. Вариаторы — в конце."""
    name = product.product_name.lower()
    cats = ' '.join(category.cat_name.lower() for category in product.category.all())
    if 'вариатор' in name or 'вариатор' in cats:
        return 5
    if name.startswith('редуктор nmrv'):
        return 0
    if name.startswith('редуктор ha '):
        return 2
    if name.startswith('редуктор h '):
        return 1
    if name.startswith('цилиндрический соосный') and 'серии r' in name:
        return 3
    return 4


def _mixer_rank(product):
    """Соосные цилиндрические, затем NMRV, B и Ba."""
    name = product.product_name.lower()
    cats = ' '.join(category.cat_name.lower() for category in product.category.all())
    if 'соосн' in cats:
        return 0
    if name.startswith('редуктор nmrv'):
        return 1
    if name.startswith('редуктор bа'):
        return 3
    if name.startswith('редуктор b '):
        return 2
    return 4


def _lift_rank(product):
    """Серия F — первой. Остальные с параллельными валами — в конце."""
    name = product.product_name.lower()
    cats = ' '.join(category.cat_name.lower() for category in product.category.all())
    if 'серии f' in name and 'параллельн' in name:
        return 0
    if 'параллельн' in cats:
        return 2
    return 1


class ProductTags(View):
    def get(self, request, tag_slug):
        producttag = get_object_or_404(Producttag, tag_slug=tag_slug)
        products = list(
            Product.objects.filter(product_tag=producttag)
            .prefetch_related('category', 'manufacturer', 'product_tag')
            .order_by('product_name')
        )
        if tag_slug == 'selskoe_hozyaistvo':
            products.sort(key=lambda product: (_agri_rank(product), product.product_name))
        elif tag_slug == 'conveyor':
            products.sort(key=lambda product: (_conveyor_rank(product), product.product_name))
        elif tag_slug == 'pishevaya_prom':
            products.sort(key=lambda product: (_food_rank(product), product.product_name))
        elif tag_slug == 'mashinostroenie':
            products.sort(key=lambda product: (_machine_rank(product), product.product_name))
        elif tag_slug == 'smesiteli':
            products.sort(key=lambda product: (_mixer_rank(product), product.product_name))
        elif tag_slug == 'podem':
            products.sort(key=lambda product: (_lift_rank(product), product.product_name))
        return render(request, 'tags.html', {
            'producttags': producttag,
            'products': products,
        })


class SingleProduct(View):
    def get(self, request, product_slug):
        product = get_object_or_404(
            Product.objects.prefetch_related('category', 'manufacturer', 'product_tag'),
            product_slug=product_slug,
        )
        category = product.category.first()
        related = []
        related_category = category
        if category and 'гидромотор' in category.cat_name.lower():
            beams = Category.objects.filter(cat_slug='reducktorni_balki').first()
            if beams:
                related = list(
                    beams.product_set.prefetch_related('category', 'manufacturer')
                    .order_by('product_name')
                )
                related_category = beams
        elif category and category.cat_slug == 'reducktorni_balki':
            hydromotors = Category.objects.filter(cat_name__contains='гидромотор').first()
            if hydromotors:
                related = list(
                    hydromotors.product_set.prefetch_related('category', 'manufacturer')
                    .order_by('product_name')
                )
                related.sort(key=lambda item: (
                    0 if '5545' in item.product_name.lower() and 'rt500' in item.product_name.lower() else 1,
                    item.product_name,
                ))
                related = related[:4]
                related_category = hydromotors
        elif 'коробка передач' in product.product_name.lower():
            planetary = Category.objects.filter(cat_slug='planetarnie_reductori').first()
            if planetary:
                related = list(
                    planetary.product_set.prefetch_related('category', 'manufacturer')
                    .order_by('product_name')[:4]
                )
                related_category = planetary
        elif category:
            related = list(
                Product.objects.filter(category=category)
                .exclude(pk=product.pk)
                .prefetch_related('category', 'manufacturer')[:4]
            )
        return render(request, 'product.html', {
            'product': product,
            'category': category,
            'related': related,
            'related_category': related_category,
        })


class Repair(View):
    def get(self, request):
        return render(request, 'repair.html')


class Contacts(View):
    def get(self, request):
        offices = Punkt.objects.exclude(
            Q(punkt_name__contains='Минск') | Q(punkt_name__contains='минск')
            | Q(punkt_short_desc__contains='Минск') | Q(punkt_short_desc__contains='минск')
        )
        regions = Region.objects.prefetch_related(Prefetch('punkt_set', queryset=offices))
        return render(request, 'contact.html', {'regions': regions})


class Manufacturers(View):
    def get(self, request, manufacturer_slug):
        manufacturer = get_object_or_404(Manufacturer, manufacturer_slug=manufacturer_slug)
        products = (
            Product.objects.filter(manufacturer=manufacturer)
            .prefetch_related('category', 'manufacturer', 'product_tag')
            .order_by('product_name')
        )
        return render(request, 'manufacturer.html', {
            'manufacturer': manufacturer,
            'products': products,
        })


class Search(View):
    def post(self, request):
        try:
            payload = json.loads(request.body or '{}')
        except json.JSONDecodeError:
            payload = {}
        query = str(payload.get('searchquery') or request.POST.get('q') or '').strip()
        return self._results(query)

    def get(self, request):
        return self._results(request.GET.get('q', '').strip())

    def _results(self, query):
        found = []
        if query:
            products = (
                Product.objects.filter(product_name__icontains=query)
                .prefetch_related('category')[:24]
            )
            for product in products:
                found.append([product.product_name, product.product_slug])
        return HttpResponse(json.dumps(found), content_type='application/json')


_REPAIR_FILE_EXT = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.heic', '.heif', '.pdf', '.doc', '.docx'}
_REPAIR_FILE_MAX = 8 * 1024 * 1024
_REPAIR_FILE_TOTAL = 20 * 1024 * 1024
_REPAIR_FILE_COUNT = 4


def _repair_attachments(request):
    uploads = request.FILES.getlist('files')
    if len(uploads) > _REPAIR_FILE_COUNT:
        return None, 'Не больше 4 файлов'
    total = 0
    ready = []
    for upload in uploads:
        name = os.path.basename(upload.name or '').replace('\x00', '')
        ext = os.path.splitext(name)[1].lower()
        if ext not in _REPAIR_FILE_EXT or not name:
            return None, 'Можно фото, PDF или документ Word'
        if upload.size > _REPAIR_FILE_MAX:
            return None, 'Каждый файл — до 8 МБ'
        total += upload.size
        if total > _REPAIR_FILE_TOTAL:
            return None, 'Все файлы вместе — до 20 МБ'
        ready.append((name, upload.read(), upload.content_type or 'application/octet-stream'))
    return ready, ''


def sendmail(request):
    if request.method != 'POST':
        return redirect('/')
    name = (request.POST.get('name') or '').strip()
    phone = (request.POST.get('phone') or '').strip()
    comment = (request.POST.get('comment') or request.POST.get('message') or '').strip()
    ajax = request.headers.get('x-requested-with') == 'XMLHttpRequest'
    topic = (request.POST.get('topic') or '').strip()
    attachments, file_error = _repair_attachments(request)
    if file_error:
        if ajax:
            return JsonResponse({'ok': False, 'error': file_error}, status=400)
        return redirect('/')
    subject = 'Заявка на ремонт с сайта' if topic == 'Ремонт редуктора' else 'Заказ звонка с сайта'
    names = ', '.join(item[0] for item in attachments)
    body = '\n'.join(part for part in (topic, name, phone, comment, names) if part)
    try:
        message = EmailMessage(
            subject,
            body,
            'info@beleuroprivod.by',
            ['tserashchuk.kirill@gmail.com'],
        )
        for filename, content, mimetype in attachments:
            message.attach(filename, content, mimetype)
        message.send(fail_silently=False)
    except Exception:
        if settings.DEBUG and ajax:
            return JsonResponse({'ok': True, 'stored': False})
        if ajax:
            return JsonResponse(
                {'ok': False, 'error': 'Не удалось отправить заявку. Позвоните нам.'},
                status=502,
            )
        raise
    if ajax:
        return JsonResponse({'ok': True})
    return redirect('/')
