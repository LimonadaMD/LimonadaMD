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

# Django
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

# local Django
from limonada.testcase import MediaRootTestCase
from forcefields.models import FfComment, Forcefield, Software, ff_path, mdp_path, validate_ff_size, \
    validate_file_extension, validate_mdp_size


class ValidatorsTest(TestCase):

    def test_validate_file_extension_accepts_zip(self):
        validate_file_extension(SimpleUploadedFile('ff.zip', b'x'))

    def test_validate_file_extension_rejects_other_extensions(self):
        with self.assertRaises(ValidationError):
            validate_file_extension(SimpleUploadedFile('ff.tar', b'x'))

    def test_validate_ff_size_accepts_small_file(self):
        f = SimpleUploadedFile('ff.zip', b'x' * 10)
        self.assertEqual(validate_ff_size(f), f)

    def test_validate_ff_size_rejects_large_file(self):
        with self.assertRaises(ValidationError):
            validate_ff_size(SimpleUploadedFile('ff.zip', b'x' * (5242880 + 1)))

    def test_validate_mdp_size_accepts_small_file(self):
        f = SimpleUploadedFile('mdp.zip', b'x' * 10)
        self.assertEqual(validate_mdp_size(f), f)

    def test_validate_mdp_size_rejects_large_file(self):
        with self.assertRaises(ValidationError):
            validate_mdp_size(SimpleUploadedFile('mdp.zip', b'x' * (209715 + 1)))


class PathHelpersTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def setUp(self):
        self.forcefield = Forcefield(name='martini 2.0', curator=self.user)
        self.forcefield.save()
        self.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        self.forcefield.software.add(self.software)

    def test_ff_path(self):
        self.assertEqual(ff_path(self.forcefield, 'anything.zip'), 'forcefields/Gromacs/martini_2.0.ff.zip')

    def test_mdp_path(self):
        self.assertEqual(mdp_path(self.forcefield, 'anything.zip'), 'forcefields/Gromacs/martini_2.0.par.zip')


class ForcefieldModelTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def setUp(self):
        self.forcefield = Forcefield(name='martini 2.0', curator=self.user)

    def test_object_name_is_name(self):
        self.assertEqual(str(self.forcefield), 'martini 2.0')

    def test_default_forcefield_type_is_all_atom(self):
        self.forcefield.save()
        self.assertEqual(self.forcefield.forcefield_type, 'AA')

    def test_file_fields_are_deferred_until_software_is_set(self):
        """skip_saving_file()/save_file_on_m2m() mirror the same pattern as Topology (lipids) and MembraneTopol
        (membranes): ff_file/mdp_file only get attached once software (needed for the upload path) is set.
        """
        self.forcefield.ff_file = SimpleUploadedFile('ff.zip', b'x')
        self.forcefield.save()
        self.assertFalse(self.forcefield.ff_file)
        software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        self.forcefield.software.add(software)
        self.assertTrue(self.forcefield.ff_file)

    def test_get_absolute_url(self):
        self.forcefield.save()
        self.assertEqual(self.forcefield.get_absolute_url(), '/forcefields/')


class SoftwareModelTest(TestCase):

    def test_object_name_is_name_and_version(self):
        software = Software.objects.create(name='Gromacs', version='2020.1', abbreviation='GR51')
        self.assertEqual(str(software), 'Gromacs 2020.1')


class FfCommentModelTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')

    def setUp(self):
        self.forcefield = Forcefield(name='martini 2.0', curator=self.user)
        self.forcefield.save()
        self.forcefield.software.add(self.software)

    def test_object_name(self):
        comment = FfComment.objects.create(forcefield=self.forcefield, comment='Nice!', user=self.user)
        self.assertIn(' Gromacs martini 2.0 ', str(comment))

    def test_forcefield_on_delete_cascade(self):
        FfComment.objects.create(forcefield=self.forcefield, comment='Nice!', user=self.user)
        self.forcefield.delete()
        self.assertEqual(FfComment.objects.count(), 0)
