from django.template.loader import get_template
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIRequestFactory

from dashboard.cms.blog_forms import BlogPostForm
from storefront.blog import blog
from api.models import User
from cms.models import BlogPost, LocaleString
from dashboard.auth import SESSION_USER_KEY


class BlogActions(TestCase):
    def setUp(self):
        admin = User.objects.create(email='editor@example.com', role=User.ROLE_ADMIN)
        session = self.client.session
        session[SESSION_USER_KEY] = admin.pk
        session.save()
        self.url = reverse('dashboard:blog-posts') + '?status=published'
        self.ids = [str(BlogPost.objects.create(title=slug, slug=slug, is_published=True).pk)
                    for slug in ('first', 'second', 'third')]

    def test_hide_one_then_bulk(self):
        self.assertContains(self.client.get(self.url), 'Hide selected')
        response = self.client.post(self.url, {'action': 'hide:'+self.ids[0], 'selected': self.ids[1:]})
        self.assertRedirects(response, self.url, fetch_redirect_response=False)
        self.assertEqual(BlogPost.objects.filter(is_published=False).get().slug, 'first')
        self.client.post(self.url, {'action': 'hide', 'selected': self.ids[:2]})
        self.assertEqual(BlogPost.objects.filter(is_published=True).get().slug, 'third')
        self.assertEqual(blog(APIRequestFactory().get('/'), slug='first').status_code, 404)

    def test_delete_requires_review_and_removes_only_selected_translations(self):
        for pk in self.ids:
            LocaleString.objects.create(object_type='cms.blog_post', object_id=pk,
                                        field_name='title', locale='ar', value='Example')
        selection = {'action': 'delete', 'selected': self.ids[:2]}
        response = self.client.post(self.url, selection)
        self.assertContains(response, 'Delete 2 posts permanently')
        self.assertEqual(BlogPost.objects.count(), 3)
        self.client.post(self.url, {**selection, 'confirm':'delete'})
        self.assertEqual(BlogPost.objects.get().slug, 'third')
        self.assertEqual(LocaleString.objects.filter(object_type='cms.blog_post').get().object_id, self.ids[2])

    def test_single_delete_ignores_other_checks_and_invalid_selection_does_nothing(self):
        response = self.client.post(self.url, {'action':'delete:'+self.ids[0], 'selected': self.ids[1:]})
        self.assertContains(response, 'Delete 1 post permanently')
        self.assertNotContains(response, 'value="'+self.ids[1]+'"')
        self.client.post(self.url, {'action':'delete', 'selected':[self.ids[1], 'bad'], 'confirm':'delete'})
        self.assertEqual(BlogPost.objects.count(), 3)
        self.client.post(self.url, {'action':'delete', 'selected':self.ids[:1], 'confirm':'delete'})
        self.assertEqual(BlogPost.objects.count(), 2)


class BlogPagination(TestCase):
    def archive(self, page, **params):
        request = APIRequestFactory().get('/', {'page': page, **params})
        data = blog(request).data['data']
        cards = ([data['featured']] if data['featured'] else []) + data['posts']
        return [card['slug'] for card in cards], data['meta']['pagination']

    def test_featured_occupies_one_slot_and_search_preserves_all_matches(self):
        for i in range(14):
            BlogPost.objects.create(slug=f'post-{i}', title=f'Guide {i}', sort_order=i,
                                    is_featured=i == 12, is_published=i != 13)
        for params in ({}, {'q': 'Guide'}):
            pages = [self.archive(n, **params) for n in (1, 2, 3)]
            self.assertEqual([len(cards) for cards, _ in pages], [6, 6, 1])
            self.assertEqual(pages[0][1]['total'], 13)
            self.assertEqual(pages[1][1]['items'], [1, 2, 3])
            self.assertEqual(pages[0][0][0], 'post-0' if params else 'post-12')
            self.assertCountEqual([slug for cards, _ in pages for slug in cards],
                                  [f'post-{i}' for i in range(13)])

    def test_six_posts_and_last_page_after_hiding(self):
        for i in range(7):
            BlogPost.objects.create(slug=f'post-{i}', title=f'Guide {i}', sort_order=i, is_published=True)
        self.assertEqual(self.archive(2)[0], ['post-6'])
        BlogPost.objects.filter(slug='post-6').update(is_published=False)
        cards, meta = self.archive(2)
        self.assertEqual(len(cards), 6)
        self.assertEqual((meta['page'], meta['total_pages'], meta['has_next']), (1, 1, False))


class BlogFlow(TestCase):
    def test_publish(self):
        self.assertEqual(reverse('dashboard:blog-post-add'), '/admin/blog/new/')
        get_template('dashboard/cms/blog_post_editor.html')
        factory = APIRequestFactory()
        data = {'title': 'Andrew Tate Takes Over Misfits Boxing'}
        draft = BlogPostForm(data)
        self.assertTrue(draft.is_valid(), draft.errors)
        post = draft.save()
        self.assertEqual(post.slug, 'andrew-tate-takes-over-misfits-boxing')
        self.assertEqual(blog(factory.get('/'), slug=post.slug).status_code, 404)
        data['is_published'] = 'on'
        self.assertFalse(BlogPostForm(data, instance=post).is_valid())
        data['content_html'] = '<p>Opening paragraph</p><h2>Next round</h2><p>Closing paragraph</p>'
        publish = BlogPostForm(data, instance=post)
        self.assertTrue(publish.is_valid(), publish.errors)
        publish.save()
        archive = blog(factory.get('/', {'q': data['title']})).data['data']
        self.assertEqual(archive['posts'][0]['slug'], post.slug)
        article = blog(factory.get('/'), slug=post.slug).data['data']
        self.assertIn('Closing paragraph', article['content_html'])
        self.assertIn('Opening paragraph', article['excerpt'])
