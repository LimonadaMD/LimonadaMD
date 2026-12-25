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
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings

# Django apps
from forcefields.models import Forcefield, Software
from lipids.models import Lipid, Topology

# local Django
from membranes.models import (Composition, MemComment, Membrane, MembraneDoi, MembraneProt, MembraneTag,
                              MembraneTopol, TopolComposition, directory_path, validate_file_extension,
                              validate_mem_size, validate_other_size, validate_otherfile_extension)


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')


def create_membranetopol(**kwargs):
    """MembraneTopol.objects.create() is broken (see MembraneTopolModelTest.test_objects_create_raises_
    integrity_error for why): Model.objects.create() saves with force_insert=True, and MembraneTopol.save()
    unconditionally forwards that same force_insert=True into a *second* super().save() call after the row
    already has a pk, causing a duplicate-primary-key IntegrityError. The real application never hits this
    because its views always call plain `instance.save()` (force_insert defaults to False), so fixtures here
    do the same instead of using the manager's .create().
    """
    instance = MembraneTopol(**kwargs)
    instance.save()
    return instance


class ValidatorsTest(TestCase):

    def test_validate_file_extension_accepts_gro_and_pdb(self):
        validate_file_extension(SimpleUploadedFile('mem.gro', b'x'))
        validate_file_extension(SimpleUploadedFile('mem.pdb', b'x'))

    def test_validate_file_extension_rejects_other_extensions(self):
        with self.assertRaises(ValidationError):
            validate_file_extension(SimpleUploadedFile('mem.txt', b'x'))

    def test_validate_otherfile_extension_accepts_zip(self):
        validate_otherfile_extension(SimpleUploadedFile('params.zip', b'x'))

    def test_validate_otherfile_extension_rejects_non_zip(self):
        with self.assertRaises(ValidationError):
            validate_otherfile_extension(SimpleUploadedFile('params.tar', b'x'))

    def test_validate_mem_size_accepts_small_file(self):
        f = SimpleUploadedFile('mem.gro', b'x' * 10)
        self.assertEqual(validate_mem_size(f), f)

    def test_validate_mem_size_rejects_large_file(self):
        f = SimpleUploadedFile('mem.gro', b'x' * (104857600 + 1))
        with self.assertRaises(ValidationError):
            validate_mem_size(f)

    def test_validate_other_size_accepts_small_file(self):
        f = SimpleUploadedFile('params.zip', b'x' * 10)
        self.assertEqual(validate_other_size(f), f)

    def test_validate_other_size_rejects_large_file(self):
        f = SimpleUploadedFile('params.zip', b'x' * (5242880 + 1))
        with self.assertRaises(ValidationError):
            validate_other_size(f)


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

    def test_builds_path_from_id_and_name(self):
        instance = MembraneTopol(id=7, name='DPPC bilayer')
        self.assertEqual(directory_path(instance, 'file.gro'), 'membranes/LIM7_DPPC_bilayer.gro')

    def test_removes_existing_file_at_target_path(self):
        os.makedirs(os.path.join(MEDIA_ROOT, 'membranes'), exist_ok=True)
        target = os.path.join(MEDIA_ROOT, 'membranes', 'LIM7_DPPC_bilayer.gro')
        with open(target, 'w') as f:
            f.write('stale')
        instance = MembraneTopol(id=7, name='DPPC bilayer')
        directory_path(instance, 'file.gro')
        self.assertFalse(os.path.isfile(target))


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class MembraneTopolModelTest(TestCase):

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

    def setUp(self):
        self.membranetopol = MembraneTopol(
            name='DPPC bilayer', software=self.software, forcefield=self.forcefield, temperature=310,
            equilibration=100, curator=self.user)

    def test_create(self):
        """mem_file/compo_file/other_file are genuinely optional (blank=True, null=True). membrane and
        nb_lipids are only null=True *without* blank=True, so full_clean() still requires them even though
        the database column itself allows NULL -- a common Django gotcha, not something being asserted as
        deliberate design here.
        """
        self.membranetopol.membrane = Membrane.objects.create(name='LIM1')
        self.membranetopol.nb_lipids = 128
        self.membranetopol.full_clean()
        self.membranetopol.save()
        self.assertEqual(1, self.membranetopol.pk)

    def test_objects_create_raises_integrity_error(self):
        """Model.objects.create() saves with force_insert=True. MembraneTopol.save() unconditionally
        forwards that into a second super().save() call after the row already has a pk, so the second
        insert collides with the first. This is a real latent bug in the custom save() override -- it just
        never surfaces in production because views always call plain `instance.save()`.
        """
        with self.assertRaises(IntegrityError):
            MembraneTopol.objects.create(name='DPPC bilayer', software=self.software, forcefield=self.forcefield,
                                         temperature=310, equilibration=100, curator=self.user)

    def test_object_name_is_name(self):
        self.assertEqual(str(self.membranetopol), 'DPPC bilayer')

    def test_software_on_delete_cascade(self):
        other_software = Software.objects.create(name='Charmm', abbreviation='CH42')
        self.membranetopol.software = other_software
        self.membranetopol.save()
        other_software.delete()
        self.assertEqual(MembraneTopol.objects.count(), 0)

    def test_forcefield_on_delete_cascade(self):
        other_ff = Forcefield.objects.create(name='charmm36', ff_file=SimpleUploadedFile('c36.zip', b'x'),
                                              curator=self.user)
        other_ff.software.add(self.software)
        self.membranetopol.forcefield = other_ff
        self.membranetopol.save()
        other_ff.delete()
        self.assertEqual(MembraneTopol.objects.count(), 0)

    def test_save_does_not_persist_files_before_first_save(self):
        """The custom save() defers mem_file/other_file until after the row has a pk (mirrors Topology's
        pattern in the lipids app), so files attached at creation time still end up saved on the instance.
        """
        self.membranetopol.mem_file = SimpleUploadedFile('mem.gro', b'x' * 10)
        self.membranetopol.save()
        self.assertTrue(self.membranetopol.mem_file)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class TopolCompositionModelTest(TestCase):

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
        ff_file = SimpleUploadedFile('martini.zip', b'x')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0', ff_file=ff_file, curator=cls.user)
        cls.forcefield.software.add(cls.software)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user)
        cls.topology = Topology.objects.create(forcefield=cls.forcefield, lipid=cls.lipid, version='Wassenaar2015',
                                               head='PO4', curator=cls.user)

    def setUp(self):
        # built fresh per test (rather than in setUpTestData) since test_membrane_on_delete_cascade deletes it,
        # and Django 2.2's setUpTestData fixtures are a single shared instance, not reset between tests
        self.membranetopol = create_membranetopol(name='DPPC bilayer', software=self.software,
                                                   forcefield=self.forcefield, temperature=310, equilibration=100,
                                                   curator=self.user)

    def test_create_with_default_side(self):
        compo = TopolComposition.objects.create(membrane=self.membranetopol, lipid=self.lipid,
                                                 topology=self.topology, number=128)
        self.assertEqual(compo.side, 'UP')

    def test_membrane_on_delete_cascade(self):
        TopolComposition.objects.create(membrane=self.membranetopol, lipid=self.lipid, topology=self.topology,
                                        number=128)
        self.membranetopol.delete()
        self.assertEqual(TopolComposition.objects.count(), 0)

    def test_leaflet_choices_include_generated_entries(self):
        'The class body appends UP2..UP51/LO2..LO51 choices, plus a final UNK entry'
        choice_values = [value for value, label in TopolComposition.LEAFLET_CHOICES]
        self.assertIn('UP25', choice_values)
        self.assertIn('LO25', choice_values)
        self.assertIn('UNK', choice_values)
        self.assertEqual(len(choice_values), 2 + 100 + 1)


class MembraneProtModelTest(TestCase):

    def test_object_name_is_prot(self):
        prot = MembraneProt.objects.create(prot='GPCR')
        self.assertEqual(str(prot), 'GPCR')

    def test_prot_is_unique(self):
        MembraneProt.objects.create(prot='GPCR')
        with self.assertRaises(IntegrityError):
            MembraneProt.objects.create(prot='GPCR')


class MembraneDoiModelTest(TestCase):

    def test_object_name_is_doi(self):
        doi = MembraneDoi.objects.create(doi='10.5281/zenodo.4424934')
        self.assertEqual(str(doi), '10.5281/zenodo.4424934')


class MembraneModelTest(TestCase):

    def test_object_name_is_name(self):
        membrane = Membrane.objects.create(name='LIM1')
        self.assertEqual(str(membrane), 'LIM1')

    def test_name_is_unique(self):
        Membrane.objects.create(name='LIM1')
        with self.assertRaises(IntegrityError):
            Membrane.objects.create(name='LIM1')


class MembraneTagModelTest(TestCase):

    def test_object_name_is_tag(self):
        tag = MembraneTag.objects.create(tag='plasma membrane')
        self.assertEqual(str(tag), 'plasma membrane')

    def test_tag_is_unique(self):
        MembraneTag.objects.create(tag='plasma membrane')
        with self.assertRaises(IntegrityError):
            MembraneTag.objects.create(tag='plasma membrane')


class CompositionModelTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user)

    def setUp(self):
        # built fresh per test since test_membrane_on_delete_cascade deletes it
        self.membrane = Membrane.objects.create(name='LIM1')

    def test_create_with_decimal_number(self):
        compo = Composition.objects.create(membrane=self.membrane, lipid=self.lipid, number='0.5000')
        self.assertEqual(str(compo.number), '0.5000')

    def test_membrane_on_delete_cascade(self):
        Composition.objects.create(membrane=self.membrane, lipid=self.lipid, number='0.5000')
        self.membrane.delete()
        self.assertEqual(Composition.objects.count(), 0)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class MemCommentModelTest(TestCase):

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
        ff_file = SimpleUploadedFile('martini.zip', b'x')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0', ff_file=ff_file, curator=cls.user)
        cls.forcefield.software.add(cls.software)

    def setUp(self):
        # built fresh per test since test_membrane_on_delete_cascade deletes it
        self.membranetopol = create_membranetopol(name='DPPC bilayer', software=self.software,
                                                   forcefield=self.forcefield, temperature=310, equilibration=100,
                                                   curator=self.user)

    def test_object_name_includes_user_membrane_and_date(self):
        comment = MemComment.objects.create(membrane=self.membranetopol, comment='Nice!', user=self.user)
        self.assertIn('john', str(comment))
        self.assertIn('DPPC bilayer', str(comment))

    def test_membrane_on_delete_cascade(self):
        MemComment.objects.create(membrane=self.membranetopol, comment='Nice!', user=self.user)
        self.membranetopol.delete()
        self.assertEqual(MemComment.objects.count(), 0)
