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
import os
import shutil
import simplejson
import tempfile

# Django
from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

# local Django
from forcefields.models import Forcefield, Software


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')


class MediaRootTestCase(TestCase):
    'Base class for tests that need a Forcefield with a real ff_file, isolated from the real media dir.'

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        cls._media_root_override = override_settings(MEDIA_ROOT=MEDIA_ROOT)
        cls._media_root_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        cls._media_root_override.disable()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def _create_forcefield(cls, curator, software, name='martini 2.0'):
        instance = Forcefield(name=name, curator=curator, ff_file=SimpleUploadedFile('ff.zip', b'x'))
        instance.save()
        instance.software.add(software)
        return instance


class FfListViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')

    def setUp(self):
        self.forcefield = self._create_forcefield(self.user, self.software)

    def test_list_renders(self):
        response = self.client.get(reverse('fflist'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_objects'].paginator.count, 1)

    def test_filter_by_forcefield_type(self):
        response = self.client.get(reverse('fflist'), {'forcefield_type': 'AA'})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.forcefield])

    def test_filter_by_ffid(self):
        response = self.client.get(reverse('fflist'), {'ffid': str(self.forcefield.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.forcefield])

    def test_filter_by_curator(self):
        other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        self._create_forcefield(other, self.software, name='charmm36')
        response = self.client.get(reverse('fflist'), {'curator': str(self.user.id)})
        self.assertEqual(response.context['page_objects'].paginator.count, 1)

    def test_per_page_is_restricted_to_allowed_values(self):
        response = self.client.get(reverse('fflist'), {'per_page': '999'})
        self.assertEqual(response.context['per_page'], 25)


class FfDetailViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.curator = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')

    def setUp(self):
        self.forcefield = self._create_forcefield(self.curator, self.software)

    def test_detail_renders(self):
        response = self.client.get(reverse('ffdetail', args=[self.forcefield.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['comments']), [])

    def test_authenticated_user_can_comment_and_curator_is_notified(self):
        """Also confirms the FfComment "None" data-quality bug (see forcefields/tests/test_models.py)
        doesn't stop the notification email from being sent -- it just corrupts its subject line.
        """
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('ffdetail', args=[self.forcefield.pk]), {'comment': 'Nice!'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('None_martini 2.0', mail.outbox[0].subject)

    def test_curator_commenting_sends_no_email(self):
        self.client.login(username='paul', password='paulpassword')
        self.client.post(reverse('ffdetail', args=[self.forcefield.pk]), {'comment': 'My own'})
        self.assertEqual(len(mail.outbox), 0)


class FfCreateUpdateDeleteViewTest(MediaRootTestCase):
    'FfCreate/FfUpdate exercise ForcefieldForm.clean() (covered in test_forms.py), so only reachability/'
    'ownership are tested here.'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')

    def setUp(self):
        self.forcefield = self._create_forcefield(self.user, self.software)

    def test_ffcreate_requires_login(self):
        response = self.client.get(reverse('ffcreate'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_ffcreate_get_renders_when_authenticated(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('ffcreate'))
        self.assertEqual(response.status_code, 200)

    def test_ffupdate_requires_login(self):
        response = self.client.get(reverse('ffupdate', args=[self.forcefield.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_ffupdate_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('ffupdate', args=[self.forcefield.pk]))
        self.assertRedirects(response, reverse('homepage'))

    def test_ffdelete_requires_login(self):
        response = self.client.get(reverse('ffdelete', args=[self.forcefield.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_ffdelete_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('ffdelete', args=[self.forcefield.pk]))
        self.assertRedirects(response, reverse('homepage'))

    def test_ffdelete_curator_can_delete(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('ffdelete', args=[self.forcefield.pk]))
        self.assertRedirects(response, reverse('fflist'))
        self.assertFalse(Forcefield.objects.filter(pk=self.forcefield.pk).exists())

    def test_ffdelete_get_confirms_deletion(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('ffdelete', args=[self.forcefield.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'forcefields/ff_delete.html')


class SoftwareAutocompleteViewTest(TestCase):

    def test_filters_by_name(self):
        Software.objects.create(name='Gromacs', abbreviation='GR51', order='1')
        Software.objects.create(name='Charmm', abbreviation='CH42', order='2')
        response = self.client.get(reverse('software-autocomplete'), {'q': 'Gromacs'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)
