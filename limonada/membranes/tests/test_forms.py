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
import tempfile
from unittest.mock import patch

# Django
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

# Django apps
from forcefields.models import Forcefield, Software
from homepage.models import Reference
from lipids.models import Lipid, Topology

# local Django
from membranes.forms import (CompositionAdminForm, CompositionForm, MemCommentAdminForm, MemCommentForm,
                             MembraneAdminForm, MembraneForm, MembraneTopolAdminForm, MembraneTopolForm,
                             SelectMembraneForm, TopolCompositionAdminForm)
from membranes.models import Membrane, MembraneDoi, MembraneTag


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')


class SelectMembraneFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional'
        form = SelectMembraneForm(data={})
        self.assertTrue(form.is_valid())


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class CompositionFormTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user)
        cls.topology = Topology.objects.create(forcefield=cls.forcefield, lipid=cls.lipid, version='Wassenaar2015',
                                               head='PO4', curator=cls.user)

    def test_valid_data(self):
        form = CompositionForm(data={'lipid': self.lipid.pk, 'topology': self.topology.pk, 'number': 128,
                                     'side': 'UP'})
        self.assertTrue(form.is_valid())

    def test_missing_required_fields_is_invalid(self):
        form = CompositionForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['lipid', 'topology', 'number']:
            self.assertIn(field, form.errors)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class MembraneTopolFormTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software)
        cls.reference = Reference.objects.create(curator=cls.user, year=2015)

    def _base_data(self):
        return {
            'name': 'DPPC bilayer', 'software': self.software.pk, 'forcefield': self.forcefield.pk,
            'temperature': 310, 'equilibration': 100, 'description': '', 'reference': [self.reference.pk],
        }

    def test_valid_without_doi(self):
        'No doi selected means clean() never calls requests.get'
        form = MembraneTopolForm(data=self._base_data())
        self.assertTrue(form.is_valid())

    @patch('membranes.forms.requests.get')
    def test_valid_doi_is_accepted(self, mock_get):
        mock_get.return_value.status_code = 200
        doi = MembraneDoi.objects.create(doi='10.5281/zenodo.4424934')
        data = self._base_data()
        data['doi'] = [doi.pk]
        form = MembraneTopolForm(data=data)
        self.assertTrue(form.is_valid())
        mock_get.assert_called_once_with('http://doi.org/10.5281/zenodo.4424934')

    @patch('membranes.forms.requests.get')
    def test_invalid_doi_is_rejected(self, mock_get):
        mock_get.return_value.status_code = 404
        doi = MembraneDoi.objects.create(doi='10.5281/zenodo.0000000')
        data = self._base_data()
        data['doi'] = [doi.pk]
        form = MembraneTopolForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn('doi', form.errors)

    def test_missing_required_fields_is_invalid(self):
        form = MembraneTopolForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['name', 'software', 'forcefield', 'temperature', 'equilibration', 'reference']:
            self.assertIn(field, form.errors)


class MembraneFormTest(TestCase):

    def test_valid_with_tag(self):
        tag = MembraneTag.objects.create(tag='plasma membrane')
        form = MembraneForm(data={'tag': [tag.pk]})
        self.assertTrue(form.is_valid())

    def test_empty_tag_is_valid(self):
        'tag is a ManyToManyField without blank=False override, so it is not actually required on the form'
        form = MembraneForm(data={})
        self.assertTrue(form.is_valid())


class MemCommentFormTest(TestCase):

    def test_form_is_valid(self):
        form = MemCommentForm(data={'comment': 'Nice membrane!'})
        self.assertTrue(form.is_valid())

    def test_blank_comment_is_valid(self):
        form = MemCommentForm(data={'comment': ''})
        self.assertTrue(form.is_valid())


class AdminFormsTest(TestCase):
    'Light smoke tests for the Django-admin-only ModelForms (fields = "__all__")'

    def test_membrane_topol_admin_form_missing_data_is_invalid(self):
        form = MembraneTopolAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_membrane_admin_form_missing_data_is_invalid(self):
        'lipids and nb_liptypes are null=True at the DB level but not blank=True, so the form still requires them'
        form = MembraneAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_topol_composition_admin_form_missing_data_is_invalid(self):
        form = TopolCompositionAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_composition_admin_form_missing_data_is_invalid(self):
        form = CompositionAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_mem_comment_admin_form_missing_data_is_invalid(self):
        form = MemCommentAdminForm(data={})
        self.assertFalse(form.is_valid())
