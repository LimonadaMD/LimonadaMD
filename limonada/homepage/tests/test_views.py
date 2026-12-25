# -*- coding: utf-8; Mode: python; tab-width: 4; indent-tabs-mode:nil; -*-
# vim: tabstop=4 expandtab shiftwidth=4 softtabstop=4
#
#    Limonada is accessible at https://limonada.univ-reims.fr/
#    Copyright (C) 2016-2020 - The Limonada Team (see the AUTHORS file)
#
#    This file is part of Limonada.
#
#    Limonada is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    Limonada is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with Limonada.  If not, see <http://www.gnu.org/licenses/>.

# standard library
import simplejson
from unittest.mock import Mock, patch

# Django
from django.contrib.auth.models import User
from django.core import mail as django_mail
from django.test import TestCase
from django.urls import reverse

# local Django
from homepage.models import Author, AuthorsList, Reference


class HomepageTests(TestCase):

    def test_homepage(self):
        """
        Display of the homepage
        """
        response = self.client.get(reverse('homepage'))
        self.assertTemplateUsed(response, 'homepage/index.html')
        self.failUnlessEqual(response.status_code, 200)


class LinksViewTest(TestCase):

    def test_links_renders(self):
        response = self.client.get(reverse('links'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'homepage/links.html')


class RefListViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.ref1 = Reference.objects.create(refid='Klauda2010b', curator=cls.user, year=2010)
        cls.ref2 = Reference.objects.create(refid='Wassenaar2015', curator=cls.user, year=2015)

    def test_list_renders(self):
        response = self.client.get(reverse('reflist'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_objects'].paginator.count, 2)

    def test_filter_by_year(self):
        response = self.client.get(reverse('reflist'), {'year': '2010'})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.ref1])

    def test_filter_by_id(self):
        response = self.client.get(reverse('reflist'), {'id': str(self.ref2.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.ref2])

    def test_sort_by_refid_descending(self):
        response = self.client.get(reverse('reflist'), {'sort': 'refid', 'dir': 'des'})
        refids = [ref.refid for ref in response.context['page_objects'].object_list]
        self.assertEqual(refids, sorted(refids, reverse=True))

    def test_per_page_is_restricted_to_allowed_values(self):
        response = self.client.get(reverse('reflist'), {'per_page': '999'})
        self.assertEqual(response.context['per_page'], 25)


class RefCreateViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('refcreate'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_get_renders_empty_forms(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('refcreate'))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context['form_add'].instance.pk)

    @patch('homepage.views.requests.get')
    @patch('homepage.models.requests.get')
    def test_search_prefills_add_form_from_doi_metadata(self, mock_validate_get, mock_view_get):
        mock_validate_get.return_value = Mock(raise_for_status=Mock())
        mock_view_get.return_value = Mock(json=Mock(return_value={
            'author': [{'family': 'Klauda', 'given': 'Jeffery'}],
            'title': 'A great paper',
            'container-title': 'J. Phys. Chem.',
            'volume': '42',
            'DOI': '10.1021/jp101759q',
            'created': {'date-parts': [[2010]]},
        }))
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('refcreate'), {'search': '1', 'doisearch': '10.1021/jp101759q'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['form_add'].initial['title'], 'A great paper')
        self.assertEqual(response.context['form_add'].initial['refid'], 'Klauda2010')

    def test_add_valid_reference_creates_authors_and_redirects(self):
        self.client.login(username='john', password='johnpassword')
        data = {
            'add': '1', 'authors': 'Klauda Jeffery, Larsson Erik', 'refid': 'Klauda2010b', 'title': 'A title',
            'journal': 'A journal', 'volume': '', 'year': '2010', 'doi': '',
        }
        response = self.client.post(reverse('refcreate'), data)
        self.assertRedirects(response, reverse('reflist'))
        ref = Reference.objects.get(refid='Klauda2010b')
        self.assertEqual(ref.curator, self.user)
        self.assertEqual(AuthorsList.objects.filter(reference=ref).count(), 2)
        self.assertTrue(Author.objects.filter(fullname='Klauda Jeffery').exists())

    def test_add_reuses_existing_author(self):
        Author.objects.create(fullname='Klauda Jeffery', given='Jeffery', familly='Klauda', curator=self.user)
        self.client.login(username='john', password='johnpassword')
        data = {
            'add': '1', 'authors': 'Klauda Jeffery', 'refid': 'Klauda2010b', 'title': 'A title',
            'journal': 'A journal', 'volume': '', 'year': '2010', 'doi': '',
        }
        self.client.post(reverse('refcreate'), data)
        self.assertEqual(Author.objects.filter(fullname='Klauda Jeffery').count(), 1)


class RefUpdateViewTest(TestCase):
    'RefUpdate has no curator/ownership check: any authenticated user can update any reference.'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')

    def setUp(self):
        self.reference = Reference.objects.create(refid='Klauda2010b', curator=self.user, year=2010)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('refupdate', args=[self.reference.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_non_curator_can_still_update(self):
        self.client.login(username='paul', password='paulpassword')
        data = {'authors': 'Klauda Jeffery', 'refid': 'Klauda2010b', 'title': 'Updated title',
                'journal': 'A journal', 'volume': '', 'year': '2010', 'doi': ''}
        response = self.client.post(reverse('refupdate', args=[self.reference.pk]), data)
        self.assertRedirects(response, reverse('reflist'))
        self.reference.refresh_from_db()
        self.assertEqual(self.reference.title, 'Updated title')

    def test_unknown_pk_redirects_to_list(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('refupdate', args=[9999]))
        self.assertRedirects(response, reverse('reflist'))


class RefDeleteViewTest(TestCase):
    'RefDelete is a plain DeleteView (only login_required is applied in urls.py): no ownership check.'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')

    def setUp(self):
        self.reference = Reference.objects.create(refid='Klauda2010b', curator=self.user, year=2010)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('refdelete', args=[self.reference.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_any_authenticated_user_can_delete(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.post(reverse('refdelete', args=[self.reference.pk]))
        self.assertRedirects(response, reverse('reflist'))
        self.assertFalse(Reference.objects.filter(pk=self.reference.pk).exists())


class ReferenceAutocompleteViewTest(TestCase):

    def test_filters_by_refid(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        Reference.objects.create(refid='Klauda2010b', curator=user, year=2010)
        Reference.objects.create(refid='Wassenaar2015', curator=user, year=2015)
        response = self.client.get(reverse('reference-autocomplete'), {'q': 'Klauda'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class AuthorAutocompleteViewTest(TestCase):

    def test_filters_by_familly_name(self):
        user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        Author.objects.create(fullname='Klauda Jeffery', given='Jeffery', familly='Klauda', curator=user)
        Author.objects.create(fullname='Larsson Erik', given='Erik', familly='Larsson', curator=user)
        response = self.client.get(reverse('author-autocomplete'), {'q': 'Klauda'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class MailViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.curator = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword',
                                               first_name='Paul', last_name='McCartney')
        cls.reference = Reference.objects.create(refid='Klauda2010b', curator=cls.curator, year=2010)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('mail'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_no_recognized_object_param_raises_nameerror(self):
        """mail() only defines `curatorid`/`email` inside the `if name != '':` block (reached when a
        recognized param maps to an *existing* object), but unconditionally reads `curatorid` right after
        building `data`. Requesting the page with no object param -- or a param pointing at a non-existent
        object -- leaves `name` as '' and crashes with NameError instead of rendering a generic mail form.
        """
        self.client.login(username='john', password='johnpassword')
        with self.assertRaises(NameError):
            self.client.get(reverse('mail'))

    def test_unknown_object_id_raises_nameerror(self):
        self.client.login(username='john', password='johnpassword')
        with self.assertRaises(NameError):
            self.client.get(reverse('mail'), {'refid': '9999'})

    def test_get_with_known_reference_prefills_curator(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('mail'), {'refid': str(self.reference.id)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['curator'], 'Paul McCartney')
        self.assertEqual(response.context['name'], 'Klauda2010b')

    def test_post_sends_email_to_curator(self):
        self.client.login(username='john', password='johnpassword')
        data = {'subject': 'Question', 'comment': 'Please check this reference', 'curation': ''}
        response = self.client.post('%s?refid=%s' % (reverse('mail'), self.reference.id), data)
        self.assertRedirects(response, reverse('reflist'))
        self.assertEqual(len(django_mail.outbox), 1)
        self.assertIn('mccartney@thebeatles.com', django_mail.outbox[0].to)

    def test_post_with_curation_request_also_notifies_admins(self):
        self.client.login(username='john', password='johnpassword')
        data = {'subject': 'Question', 'comment': 'I would like to curate this', 'curation': 'on'}
        response = self.client.post('%s?refid=%s' % (reverse('mail'), self.reference.id), data)
        self.assertRedirects(response, reverse('reflist'))
        self.assertEqual(len(django_mail.outbox[0].to), 2)
