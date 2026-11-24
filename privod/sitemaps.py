from django.contrib.sitemaps import Sitemap
from django.http import HttpResponse
from django.urls import reverse

from privod.models import Category, Manufacturer, Product, Producttag


class StaticViewSitemap(Sitemap):
    def items(self):
        return [
            ('home', 1.0, 'weekly'),
            ('categorys', 0.8, 'weekly'),
            ('contact', 0.4, 'monthly'),
            ('repair', 0.5, 'monthly'),
        ]

    def location(self, item):
        return reverse(item[0])

    def priority(self, item):
        return item[1]

    def changefreq(self, item):
        return item[2]


class CategorySitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.7

    def items(self):
        return Category.objects.all().order_by('cat_name')

    def lastmod(self, obj):
        return obj.pub_date

    def location(self, obj):
        return reverse('products', args=[obj.cat_slug])


class ProductSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return Product.objects.all().order_by('product_name')

    def lastmod(self, obj):
        return obj.pub_date

    def location(self, obj):
        return reverse('product', args=[obj.product_slug])


class TagSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.6

    def items(self):
        return Producttag.objects.all().order_by('tag_name')

    def location(self, obj):
        return reverse('producttag', args=[obj.tag_slug])


class ManufacturerSitemap(Sitemap):
    changefreq = 'monthly'
    priority = 0.5

    def items(self):
        return Manufacturer.objects.all().order_by('manufacturer_name')

    def location(self, obj):
        return reverse('manufacturer', args=[obj.manufacturer_slug])


SITEMAPS = {
    'pages': StaticViewSitemap,
    'categories': CategorySitemap,
    'products': ProductSitemap,
    'tags': TagSitemap,
    'manufacturers': ManufacturerSitemap,
}


def robots(request):
    sitemap = request.build_absolute_uri('/sitemap.xml')
    body = (
        'User-agent: *\n'
        'Allow: /\n'
        'Disallow: /admin/\n'
        'Disallow: /search\n'
        'Disallow: /sendmail/\n'
        'Disallow: /editorjs/\n'
        '\n'
        f'Sitemap: {sitemap}\n'
    )
    return HttpResponse(body, content_type='text/plain; charset=utf-8')
