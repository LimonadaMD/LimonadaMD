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

# Django
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

# Django apps
from forcefields.models import Forcefield, Software
from membranes.models import MembraneTopol

# local Django
from properties.forms import LI_PropertyAdminForm, LI_PropertyForm, SelectForm
from properties.models import AnalysisSoftware


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')


class SelectFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional'
        form = SelectForm(data={})
        self.assertTrue(form.is_valid())


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class LI_PropertyFormTest(TestCase):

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
        cls.software_dep = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software_dep)
        cls.analysissoftware = AnalysisSoftware.objects.create(software='FATSLiM')

    def setUp(self):
        self.membranetopol = MembraneTopol(name='DPPC bilayer', software=self.software_dep,
                                           forcefield=self.forcefield, temperature=310, equilibration=100,
                                           curator=self.user)
        self.membranetopol.save()

    def test_valid_data(self):
        data_file = SimpleUploadedFile('data.xvg', b'@TYPE xy\n0.0 1.0\n')
        form = LI_PropertyForm(data={'prop': 'APL', 'membranetopol': self.membranetopol.pk,
                                     'software': self.analysissoftware.pk, 'description': ''},
                               files={'data_file': data_file})
        self.assertTrue(form.is_valid())

    def test_data_file_is_required(self):
        form = LI_PropertyForm(data={'prop': 'APL', 'membranetopol': self.membranetopol.pk,
                                     'software': self.analysissoftware.pk, 'description': ''})
        self.assertFalse(form.is_valid())
        self.assertIn('data_file', form.errors)

    def test_missing_required_fields_is_invalid(self):
        form = LI_PropertyForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['membranetopol', 'data_file']:
            self.assertIn(field, form.errors)
        self.assertNotIn('software', form.errors)


class AdminFormsTest(TestCase):

    def test_li_property_admin_form_missing_data_is_invalid(self):
        form = LI_PropertyAdminForm(data={})
        self.assertFalse(form.is_valid())
