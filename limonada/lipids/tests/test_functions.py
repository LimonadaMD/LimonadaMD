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
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings

# local Django
from lipids.functions import (Atom, amberrun, atnames, cd, charmmrun, findcgbonds, findresname, get_residues,
                              gmxrun, residuetypes)


MEDIA_INIT = settings.MEDIA_ROOT
MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')
MEDIA_TMP = os.path.join(MEDIA_ROOT, 'tmp')


# A minimal, well-formed .gro line: resid(5) resname(5) atomname(5) atomid(5) then 3 coordinates.
GRO_ATOM_LINE = '{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n'.format(1, 'POPC', 'PO4', 1, 0.0, 0.0, 0.0)
GRO_CONTENT = 'title\n1\n%sbox\n' % GRO_ATOM_LINE

# A minimal, well-formed .pdb ATOM line: columns follow the fixed-width PDB format.
PDB_ATOM_LINE = 'ATOM      1  PO4 POPC    1       0.000   0.000   0.000\n'
PDB_CONTENT = 'TITLE     test\nCRYST1\n%sEND\n' % PDB_ATOM_LINE


class AtomTest(SimpleTestCase):

    def test_gro_line_is_parsed(self):
        resname, atomname, resid, atomid, coord, index = Atom(GRO_ATOM_LINE, '.gro', 0)
        self.assertEqual(resname, 'POPC')
        self.assertEqual(atomname, 'PO4')
        self.assertEqual(resid, 1)
        self.assertEqual(atomid, 1)

    def test_pdb_line_is_parsed(self):
        resname, atomname, resid, atomid, coord, index = Atom(PDB_ATOM_LINE, '.pdb', 0)
        self.assertEqual(resname, 'POPC')
        self.assertEqual(atomname, 'PO4')
        self.assertEqual(resid, 1)
        self.assertEqual(atomid, 1)

    def test_malformed_line_returns_error(self):
        self.assertEqual(Atom('not a valid gro line\n', '.gro', 0), 'error')

    def test_unknown_extension_returns_none(self):
        self.assertIsNone(Atom(GRO_ATOM_LINE, '.xyz', 0))


class CdTest(SimpleTestCase):

    def test_changes_and_restores_directory(self):
        prevdir = os.getcwd()
        tmpdir = tempfile.mkdtemp()
        try:
            with cd(tmpdir):
                self.assertEqual(os.getcwd(), os.path.realpath(tmpdir))
            self.assertEqual(os.getcwd(), prevdir)
        finally:
            shutil.rmtree(tmpdir)

    def test_restores_directory_even_on_exception(self):
        prevdir = os.getcwd()
        tmpdir = tempfile.mkdtemp()
        try:
            with self.assertRaises(ValueError):
                with cd(tmpdir):
                    raise ValueError('boom')
            self.assertEqual(os.getcwd(), prevdir)
        finally:
            shutil.rmtree(tmpdir)


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class ResiduetypesTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        shutil.copy(os.path.join(MEDIA_INIT, 'residuetypes.dat'), os.path.join(MEDIA_ROOT, 'residuetypes.dat'))
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    def test_returns_dict_of_residue_types(self):
        residues = residuetypes()
        self.assertIsInstance(residues, dict)
        self.assertEqual(residues.get('ARGN'), 'Protein')


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class RunNotInstalledTest(TestCase):
    'gmxrun/charmmrun/amberrun each short-circuit to (False, rand) when the MD software is not installed.'

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_TMP, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    def test_gmxrun_not_installed(self):
        itp_file = SimpleUploadedFile('popc.itp', b'; topology\n')
        gro_file = SimpleUploadedFile('popc.gro', GRO_CONTENT.encode())
        error, rand = gmxrun('POPC', '/media/forcefields/martini.zip', itp_file, gro_file, 'GR51')
        self.assertFalse(error)
        self.assertTrue(rand.isdigit())

    def test_charmmrun_not_installed(self):
        str_file = SimpleUploadedFile('popc.str', b'RESI POPC\n')
        pdb_file = SimpleUploadedFile('popc.pdb', PDB_CONTENT.encode())
        error, rand = charmmrun('POPC', '/media/forcefields/charmm.zip', str_file, pdb_file, 'CH42')
        self.assertFalse(error)
        self.assertTrue(rand.isdigit())

    def test_amberrun_not_installed(self):
        lib_file = SimpleUploadedFile('popc.lib', b'!!index array str\n')
        pdb_file = SimpleUploadedFile('popc.pdb', PDB_CONTENT.encode())
        error, rand = amberrun('POPC', '/media/forcefields/amber.zip', lib_file, pdb_file, 'AM18')
        self.assertFalse(error)
        self.assertTrue(rand.isdigit())


class FindcgbondsTest(TestCase):
    'findcgbonds() reads its file relative to settings.BASE_DIR (it is passed a FileField .url).'

    def setUp(self):
        self.files = []

    def tearDown(self):
        for path in self.files:
            if os.path.isfile(path):
                os.remove(path)

    def _write(self, name, content):
        path = os.path.join(settings.BASE_DIR, name)
        with open(path, 'w') as f:
            f.write(content)
        self.files.append(path)
        return '/%s' % name

    def test_bonds_are_parsed_from_itp_file(self):
        itp_content = (
            '[ moleculetype ]\n'
            'POPC 1\n\n'
            '[ atoms ]\n'
            '1 P4 1 POPC PO4 1\n\n'
            '[ bonds ]\n'
            '1 2 1 0.47 1250\n'
            '2 3 1 0.47 1250\n\n'
            '[ angles ]\n'
            '1 2 3 2 120 25\n'
        )
        url = self._write('test_findcgbonds_popc.itp', itp_content)
        bonds = findcgbonds(url)
        self.assertEqual(bonds, [[0, 1], [1, 2]])

    def test_no_bonds_section_returns_empty_list(self):
        url = self._write('test_findcgbonds_nobonds.itp', '[ moleculetype ]\nPOPC 1\n')
        bonds = findcgbonds(url)
        self.assertEqual(bonds, [])


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class AtnamesTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_TMP, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    def test_gro_atom_names(self):
        gro_file = SimpleUploadedFile('popc.gro', GRO_CONTENT.encode())
        self.assertEqual(atnames(gro_file), ['PO4'])

    def test_pdb_atom_names(self):
        pdb_file = SimpleUploadedFile('popc.pdb', PDB_CONTENT.encode())
        self.assertEqual(atnames(pdb_file), ['PO4'])

    def test_gro_with_too_few_lines_returns_empty_list(self):
        gro_file = SimpleUploadedFile('empty.gro', b'title\n0\n')
        self.assertEqual(atnames(gro_file), [])


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class FindresnameTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_TMP, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    def test_charmm_resi_is_found(self):
        str_file = SimpleUploadedFile('popc.str', b'* comment\nRESI POPC   0.00\n')
        self.assertEqual(findresname(str_file, 'Charmm'), 'POPC')

    def test_other_software_returns_empty_string(self):
        str_file = SimpleUploadedFile('popc.str', b'RESI POPC   0.00\n')
        self.assertEqual(findresname(str_file, 'Gromacs'), '')


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class GetResiduesTest(TestCase):

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_TMP, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    def test_gro_residues_are_found(self):
        gro_file = SimpleUploadedFile('popc.gro', GRO_CONTENT.encode())
        self.assertEqual(get_residues(gro_file), ['POPC'])

    def test_gro_with_too_few_lines_returns_empty_list(self):
        gro_file = SimpleUploadedFile('empty.gro', b'title\n0\n')
        self.assertEqual(get_residues(gro_file), [])

    def test_pdb_structure_raises_known_bug(self):
        """get_residues() has a pre-existing bug: its .pdb branch checks the undefined name
        `extension` instead of `ext`, so any .pdb upload raises NameError instead of being parsed.
        This test documents the current (buggy) behaviour; once lipids/functions.py is fixed to
        use `ext`, this test should be replaced with a real assertion on the parsed residue list.
        """
        pdb_file = SimpleUploadedFile('popc.pdb', PDB_CONTENT.encode())
        with self.assertRaises(NameError):
            get_residues(pdb_file)
