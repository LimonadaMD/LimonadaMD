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
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

# Django apps
from forcefields.models import Forcefield, Software
from membranes.models import MembraneTopol

# local Django
from properties.models import AnalysisSoftware, LI_Property, directory_path, validate_file_extension, \
    validate_file_size


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')


class ValidatorsTest(TestCase):

    def test_validate_file_extension_accepts_xvg(self):
        validate_file_extension(SimpleUploadedFile('data.xvg', b'x'))

    def test_validate_file_extension_rejects_other_extensions(self):
        with self.assertRaises(ValidationError):
            validate_file_extension(SimpleUploadedFile('data.txt', b'x'))

    def test_validate_file_size_accepts_small_file(self):
        validate_file_size(SimpleUploadedFile('data.xvg', b'x' * 10))

    def test_validate_file_size_rejects_large_file(self):
        with self.assertRaises(ValidationError):
            validate_file_size(SimpleUploadedFile('data.xvg', b'x' * (209715 + 1)))


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class DirectoryPathTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def test_builds_path_from_search_name(self):
        instance = LI_Property(search_name='LIM1_Area_per_lipid-1')
        self.assertEqual(directory_path(instance, 'data.xvg'), 'properties/LIM1_Area_per_lipid-1.xvg')

    def test_removes_existing_file_at_target_path(self):
        os.makedirs(os.path.join(MEDIA_ROOT, 'properties'), exist_ok=True)
        target = os.path.join(MEDIA_ROOT, 'properties', 'LIM1_Area_per_lipid-1.xvg')
        with open(target, 'w') as f:
            f.write('stale')
        instance = LI_Property(search_name='LIM1_Area_per_lipid-1')
        directory_path(instance, 'data.xvg')
        self.assertFalse(os.path.isfile(target))


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class LI_PropertyModelTest(TestCase):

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

    def setUp(self):
        # built fresh per test (rather than in setUpTestData) since test_membranetopol_on_delete_cascade and
        # test_software_on_delete_cascade delete shared dependencies
        self.membranetopol = MembraneTopol(name='DPPC bilayer', software=self.software_dep,
                                           forcefield=self.forcefield, temperature=310, equilibration=100,
                                           curator=self.user)
        self.membranetopol.save()
        self.analysissoftware = AnalysisSoftware.objects.create(software='FATSLiM')
        self.li_property = LI_Property(
            prop='APL', membranetopol=self.membranetopol, software=self.analysissoftware, index=1,
            curator=self.user)

    def test_create(self):
        'LI_Property must have membranetopol, software and curator. index is nullable but not blank.'
        self.li_property.full_clean()
        self.li_property.save()
        self.assertEqual(1, self.li_property.pk)

    def test_default_prop_is_area_per_lipid(self):
        prop = LI_Property(membranetopol=self.membranetopol, software=self.analysissoftware, curator=self.user)
        self.assertEqual(prop.prop, 'APL')

    def test_object_name_is_search_name(self):
        self.li_property.search_name = 'LIM1_Area_per_lipid-1'
        self.assertEqual(str(self.li_property), 'LIM1_Area_per_lipid-1')

    def test_membranetopol_on_delete_cascade(self):
        self.li_property.save()
        self.membranetopol.delete()
        self.assertEqual(LI_Property.objects.count(), 0)

    def test_software_on_delete_cascade(self):
        self.li_property.save()
        self.analysissoftware.delete()
        self.assertEqual(LI_Property.objects.count(), 0)


class AnalysisSoftwareModelTest(TestCase):

    def test_object_name_is_software(self):
        software = AnalysisSoftware.objects.create(software='FATSLiM')
        self.assertEqual(str(software), 'FATSLiM')
