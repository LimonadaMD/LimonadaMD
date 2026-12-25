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
from unittest.mock import patch

# Django
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

# Django apps
from forcefields.models import Forcefield, Software
from membranes.models import MembraneTopol

# local Django
from properties.models import AnalysisSoftware, LI_Property


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')

BOKEH_DATA_PATCH_TARGET = 'properties.views.bokeh_data'
BOKEH_DATA_STUB = (True, '<script>stub</script>', '<div>stub</div>')


class MediaRootTestCase(TestCase):
    'Base class for tests that need an LI_Property, isolated from the real media dir.'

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


class PropListViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software_dep = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software_dep)
        cls.analysissoftware = AnalysisSoftware.objects.create(software='FATSLiM')

    def setUp(self):
        self.membranetopol = MembraneTopol(name='DPPC bilayer', software=self.software_dep,
                                           forcefield=self.forcefield, temperature=310, equilibration=100,
                                           curator=self.user,
                                           compo_file=SimpleUploadedFile('compo.txt', b'POPC 128\n'))
        self.membranetopol.save()
        self.li_property = LI_Property(
            prop='APL', membranetopol=self.membranetopol, software=self.analysissoftware, index=1,
            curator=self.user, data_file=SimpleUploadedFile('data.xvg', b'0.0 1.0\n1.0 1.1\n'))
        self.li_property.save()

    @patch(BOKEH_DATA_PATCH_TARGET, return_value=BOKEH_DATA_STUB)
    def test_list_renders(self, mock_bokeh):
        response = self.client.get(reverse('proplist'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_objects'].paginator.count, 1)

    @patch(BOKEH_DATA_PATCH_TARGET, return_value=BOKEH_DATA_STUB)
    def test_filter_by_propid(self, mock_bokeh):
        response = self.client.get(reverse('proplist'), {'propid': str(self.li_property.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.li_property])

    @patch(BOKEH_DATA_PATCH_TARGET, return_value=BOKEH_DATA_STUB)
    def test_filter_by_memid(self, mock_bokeh):
        response = self.client.get(reverse('proplist'), {'memid': str(self.membranetopol.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.li_property])

    @patch(BOKEH_DATA_PATCH_TARGET, return_value=BOKEH_DATA_STUB)
    def test_per_page_is_restricted_to_allowed_values(self, mock_bokeh):
        response = self.client.get(reverse('proplist'), {'per_page': '999'})
        self.assertEqual(response.context['per_page'], 25)

    def test_list_renders_a_real_plot(self):
        response = self.client.get(reverse('proplist'))
        self.assertContains(response, 'bk-root')


class PropDetailViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software_dep = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software_dep)
        cls.analysissoftware = AnalysisSoftware.objects.create(software='FATSLiM')

    def setUp(self):
        self.membranetopol = MembraneTopol(name='DPPC bilayer', software=self.software_dep,
                                           forcefield=self.forcefield, temperature=310, equilibration=100,
                                           curator=self.user,
                                           compo_file=SimpleUploadedFile('compo.txt', b'POPC 128\n'))
        self.membranetopol.save()
        self.li_property = LI_Property(
            prop='APL', membranetopol=self.membranetopol, software=self.analysissoftware, index=1,
            curator=self.user, data_file=SimpleUploadedFile('data.xvg', b'0.0 1.0\n1.0 1.1\n'))
        self.li_property.save()

    @patch(BOKEH_DATA_PATCH_TARGET, return_value=BOKEH_DATA_STUB)
    def test_detail_renders(self, mock_bokeh):
        response = self.client.get(reverse('propdetail', args=[self.li_property.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['script'], '<script>stub</script>')

    def test_detail_renders_a_real_plot(self):
        response = self.client.get(reverse('propdetail', args=[self.li_property.pk]))
        self.assertContains(response, 'bk-root')


class PropCreateUpdateDeleteViewTest(MediaRootTestCase):
    'PropCreate/PropUpdate write through hardcoded "media/" paths, so only reachability/ownership are tested.'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.software_dep = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software_dep)
        cls.analysissoftware = AnalysisSoftware.objects.create(software='FATSLiM')

    def setUp(self):
        self.membranetopol = MembraneTopol(name='DPPC bilayer', software=self.software_dep,
                                           forcefield=self.forcefield, temperature=310, equilibration=100,
                                           curator=self.user,
                                           compo_file=SimpleUploadedFile('compo.txt', b'POPC 128\n'))
        self.membranetopol.save()
        self.li_property = LI_Property(
            prop='APL', membranetopol=self.membranetopol, software=self.analysissoftware, index=1,
            curator=self.user, data_file=SimpleUploadedFile('data.xvg', b'0.0 1.0\n1.0 1.1\n'))
        self.li_property.save()

    def test_propcreate_requires_login(self):
        response = self.client.get(reverse('propcreate'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_propcreate_get_renders_when_authenticated(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('propcreate'))
        self.assertEqual(response.status_code, 200)

    def test_propupdate_requires_login(self):
        response = self.client.get(reverse('propupdate', args=[self.li_property.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_propupdate_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('propupdate', args=[self.li_property.pk]))
        self.assertRedirects(response, reverse('homepage'))

    def test_propupdate_unknown_pk_redirects_to_list(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('propupdate', args=[9999]))
        self.assertRedirects(response, reverse('memlist'))

    def test_propdelete_requires_login(self):
        response = self.client.get(reverse('propdelete', args=[self.li_property.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_propdelete_authenticated_user_can_delete(self):
        'PropDelete is a plain DeleteView (no curator check), so any logged-in user can delete any property.'
        self.client.login(username='paul', password='paulpassword')
        response = self.client.post(reverse('propdelete', args=[self.li_property.pk]))
        self.assertRedirects(response, reverse('memlist'))
        self.assertFalse(LI_Property.objects.filter(pk=self.li_property.pk).exists())


class PropAutocompleteViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software_dep = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software_dep)
        cls.analysissoftware = AnalysisSoftware.objects.create(software='FATSLiM')

    def setUp(self):
        self.membranetopol = MembraneTopol(name='DPPC bilayer', software=self.software_dep,
                                           forcefield=self.forcefield, temperature=310, equilibration=100,
                                           curator=self.user,
                                           compo_file=SimpleUploadedFile('compo.txt', b'POPC 128\n'))
        self.membranetopol.save()
        self.li_property = LI_Property(
            prop='APL', membranetopol=self.membranetopol, software=self.analysissoftware, index=1,
            curator=self.user, data_file=SimpleUploadedFile('data.xvg', b'0.0 1.0\n1.0 1.1\n'),
            search_name='LIM1_Area_per_lipid-1')
        self.li_property.save()

    def test_filters_by_query(self):
        response = self.client.get(reverse('prop-autocomplete'), {'q': 'Area_per_lipid'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class AnalysisSoftwareAutocompleteViewTest(TestCase):

    def test_filters_by_software(self):
        AnalysisSoftware.objects.create(software='FATSLiM')
        AnalysisSoftware.objects.create(software='GridMAT-MD')
        response = self.client.get(reverse('analysissoftware-autocomplete'), {'q': 'FATSLiM'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)
