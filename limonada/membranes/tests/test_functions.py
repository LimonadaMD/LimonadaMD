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
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

# Django apps
from forcefields.models import Forcefield, Software
from lipids.models import Lipid, ResidueList, Topology, TopologyResidue

# local Django
from membranes.functions import Atom, compo_isvalid, lipid_residues, membrane_residues, nb_lip_per_leaflet
from membranes.models import MembraneTopol, TopolComposition


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')

# A minimal, well-formed .gro file for a coarse-grained lipid: this app's data model (Topology/ResidueList)
# treats each MARTINI bead (PO4, GL1, ...) as its own .gro "residue" -- its own resid and its own resname
# equal to the bead name -- rather than grouping all of a lipid's beads under one shared resname like 'POPC'.
GRO_LINES = [
    '{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n'.format(1, 'PO4', 'PO4', 1, 0.0, 0.0, 0.0),
    '{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n'.format(2, 'GL1', 'GL1', 2, 0.0, 0.0, 0.0),
    '{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n'.format(3, 'W', 'W', 3, 0.0, 0.0, 0.0),
    '{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n'.format(4, 'NA+', 'NA+', 4, 0.0, 0.0, 0.0),
]
GRO_CONTENT = 'title\n4\n' + ''.join(GRO_LINES) + ' box\n'


class AtomTest(TestCase):

    def test_gro_line_is_parsed(self):
        resname, atomname, resid, atomid, coord, index = Atom(GRO_LINES[1], '.gro', 0)
        self.assertEqual(resname, 'GL1')
        self.assertEqual(atomname, 'GL1')
        self.assertEqual(resid, 2)
        self.assertEqual(atomid, 2)

    def test_malformed_line_returns_error(self):
        self.assertEqual(Atom('not a valid gro line\n', '.gro', 0), 'error')


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class LipidResiduesTest(TestCase):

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
        cls.res_po4 = TopologyResidue.objects.create(name='PO4')
        cls.res_gl1 = TopologyResidue.objects.create(name='GL1')
        ResidueList.objects.create(topology=cls.topology, residue=cls.res_po4, position=1)
        ResidueList.objects.create(topology=cls.topology, residue=cls.res_gl1, position=2)

    def test_returns_residue_list_and_first_residue_index(self):
        lipidresidues, lipidfirstres = lipid_residues(self.forcefield)
        self.assertEqual(lipidresidues['POPC'], [['PO4', 'GL1']])
        self.assertEqual(lipidfirstres['PO4']['POPC'], [['PO4', 'GL1']])

    def test_forcefield_without_topologies_returns_empty_dicts(self):
        other_ff = Forcefield.objects.create(name='charmm36', ff_file=SimpleUploadedFile('c36.zip', b'x'),
                                              curator=self.user)
        lipidresidues, lipidfirstres = lipid_residues(other_ff)
        self.assertEqual(lipidresidues, {})
        self.assertEqual(lipidfirstres, {})


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class MembraneResiduesTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        shutil.copy(os.path.join(settings.BASE_DIR, 'media', 'residuetypes.dat'),
                    os.path.join(MEDIA_ROOT, 'residuetypes.dat'))
        with open(os.path.join(MEDIA_ROOT, 'membrane.gro'), 'w') as f:
            f.write(GRO_CONTENT)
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
        res_po4 = TopologyResidue.objects.create(name='PO4')
        res_gl1 = TopologyResidue.objects.create(name='GL1')
        ResidueList.objects.create(topology=cls.topology, residue=res_po4, position=1)
        ResidueList.objects.create(topology=cls.topology, residue=res_gl1, position=2)

    def test_classifies_lipid_water_and_ion_residues(self):
        memresidues, lipresidues, othermol, residues, headers = membrane_residues('membrane.gro', self.forcefield)
        self.assertEqual(lipresidues, [['POPC', '1']])
        # W is Water and NA+ is Ion per residuetypes.dat; both are surfaced via othermol
        self.assertIn('Water', othermol)
        self.assertIn('Ion', othermol)
        resnames = [entry[0] for entry in memresidues]
        self.assertIn('POPC', resnames)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class CompoIsvalidTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        shutil.copy(os.path.join(settings.BASE_DIR, 'media', 'residuetypes.dat'),
                    os.path.join(MEDIA_ROOT, 'residuetypes.dat'))
        with open(os.path.join(MEDIA_ROOT, 'membrane.gro'), 'w') as f:
            f.write(GRO_CONTENT)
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
        res_po4 = TopologyResidue.objects.create(name='PO4')
        res_gl1 = TopologyResidue.objects.create(name='GL1')
        ResidueList.objects.create(topology=cls.topology, residue=res_po4, position=1)
        ResidueList.objects.create(topology=cls.topology, residue=res_gl1, position=2)

    def test_matching_composition_returns_no_errors(self):
        data = {'form-TOTAL_FORMS': '1', 'form-0-lipid': str(self.lipid.pk), 'form-0-number': '1'}
        errors = compo_isvalid('membrane.gro', self.forcefield, data)
        self.assertEqual(errors, [])

    def test_mismatched_composition_returns_error(self):
        data = {'form-TOTAL_FORMS': '1', 'form-0-lipid': str(self.lipid.pk), 'form-0-number': '5'}
        errors = compo_isvalid('membrane.gro', self.forcefield, data)
        self.assertEqual(len(errors), 1)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class NbLipPerLeafletTest(TestCase):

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

    def setUp(self):
        instance = MembraneTopol(name='DPPC bilayer', software=self.software, forcefield=self.forcefield,
                                 temperature=310, equilibration=100, curator=self.user)
        instance.save()
        self.membranetopol = instance
        TopolComposition.objects.create(membrane=self.membranetopol, lipid=self.lipid, topology=self.topology,
                                        number=64, side='UP')
        TopolComposition.objects.create(membrane=self.membranetopol, lipid=self.lipid, topology=self.topology,
                                        number=60, side='LO')

    def test_aggregates_number_by_side(self):
        nblip = nb_lip_per_leaflet(self.membranetopol)
        self.assertEqual(nblip, {'UP': 64, 'LO': 60})
