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

# third-party
from PIL import Image

# Django
from django.contrib.auth.models import User
from django.conf import settings
from django.core.files import File
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

# Django apps
from forcefields.models import Forcefield, Software
from homepage.models import Reference

# local Django
from lipids.forms import (LipidAdminForm, LipidForm, LmidForm, ResidueListAdminForm, SelectLipidForm,
                          SelectTopologyForm, TopCommentAdminForm, TopCommentForm, TopologyAdminForm, TopologyForm)
from lipids.models import Lipid, Topology, TopComment


MEDIA_INIT = settings.MEDIA_ROOT
MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')
MEDIA_TMP = os.path.join(MEDIA_ROOT, 'tmp')
MEDIA_LIPIDS = os.path.join(MEDIA_ROOT, 'lipids')
MEDIA_TOPOLOGIES = os.path.join(MEDIA_ROOT, 'topologies')


class LmidFormTest(TestCase):

    def test_lmid_starting_with_li_is_valid(self):
        'LI-prefixed LMIDs do not require a LipidMaps lookup'
        form = LmidForm(data={'lmidsearch': 'LIGP01010005'})
        self.assertTrue(form.is_valid())

    def test_lmid_not_starting_with_lm_or_li_is_invalid(self):
        form = LmidForm(data={'lmidsearch': 'XXGP01010005'})
        self.assertFalse(form.is_valid())

    @patch('lipids.models.requests.get')
    def test_lmid_starting_with_lm_is_validated_against_lipidmaps(self, mock_get):
        'LM-prefixed LMIDs are checked against the LipidMaps REST API'
        mock_get.return_value.json.return_value = {'lm_id': 'LMGP01010005'}
        form = LmidForm(data={'lmidsearch': 'LMGP01010005'})
        self.assertTrue(form.is_valid())
        mock_get.assert_called_once()

    @patch('lipids.models.requests.get')
    def test_lmid_starting_with_lm_and_not_found_is_invalid(self, mock_get):
        mock_get.return_value.json.return_value = []
        form = LmidForm(data={'lmidsearch': 'LMGP99999999'})
        self.assertFalse(form.is_valid())

    def test_empty_lmid_is_invalid(self):
        form = LmidForm(data={'lmidsearch': ''})
        self.assertFalse(form.is_valid())


@override_settings(MEDIA_ROOT=MEDIA_ROOT) # Tests are run in a temporary media directory
class LipidFormTest(TestCase):

    def _create_image(self, ext, size):
        with tempfile.NamedTemporaryFile(suffix='.%s' % ext.lower(), delete=False, dir=MEDIA_ROOT) as f:
            image = Image.new('RGB', (size, size), 'white')
            image.save(f, 'PNG' if ext.upper() == 'PNG' else 'JPEG')
        return open(f.name, mode='rb')

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        os.makedirs(MEDIA_LIPIDS, exist_ok=True)
        shutil.copy(os.path.join(MEDIA_INIT, 'residuetypes.dat'), os.path.join(MEDIA_ROOT, 'residuetypes.dat'))
        User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def setUp(self):
        self.image = self._create_image('PNG', 200)
        self.data = {
            'name': 'POPC',
            'lmid': 'LIGP01010005',
            'core': 'Glycerophospholipids',
            'main_class': 'Glycerophosphocholines',
            'com_name': 'PC(16:0/18:1(9Z))',
        }

    def tearDown(self):
        self.image.close()

    def test_form_with_required_fields_is_valid(self):
        img = SimpleUploadedFile(name='popc.png', content=self.image.read(), content_type='image/png')
        form = LipidForm(data=self.data, files={'img': img})
        self.assertTrue(form.is_valid())

    def test_form_without_image_is_valid(self):
        'img is not required'
        form = LipidForm(data=self.data)
        self.assertTrue(form.is_valid())

    def test_form_without_name_is_invalid(self):
        data = self.data.copy()
        del data['name']
        form = LipidForm(data=data)
        self.assertFalse(form.is_valid())

    def test_form_with_invalid_name_is_invalid(self):
        'name must be 4 uppercase alphanumeric characters'
        data = self.data.copy()
        data['name'] = 'popc'
        form = LipidForm(data=data)
        self.assertFalse(form.is_valid())

    def test_form_with_name_used_for_a_residue_is_invalid(self):
        'ARGN is a protein residue name listed in residuetypes.dat'
        data = self.data.copy()
        data['name'] = 'ARGN'
        form = LipidForm(data=data)
        self.assertFalse(form.is_valid())

    def test_form_with_wrong_image_extension_is_invalid(self):
        with tempfile.NamedTemporaryFile(suffix='.gif', delete=False, dir=MEDIA_ROOT) as f:
            Image.new('RGB', (10, 10), 'white').save(f, 'GIF')
        with open(f.name, mode='rb') as gif:
            img = SimpleUploadedFile(name='popc.gif', content=gif.read(), content_type='image/gif')
        form = LipidForm(data=self.data, files={'img': img})
        self.assertFalse(form.is_valid())


class SelectLipidFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional'
        form = SelectLipidForm(data={})
        self.assertTrue(form.is_valid())


class SelectTopologyFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional'
        form = SelectTopologyForm(data={})
        self.assertTrue(form.is_valid())


@override_settings(MEDIA_ROOT=MEDIA_ROOT) # Tests are run in a temporary media directory
class TopologyFormTest(TestCase):

    def _create_file(self, ext, content='x\n'):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.%s' % ext.lower(), delete=False, dir=MEDIA_ROOT) as f:
            f.write(content)
        return open(f.name, mode='rb')

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        os.makedirs(MEDIA_TMP, exist_ok=True)
        os.makedirs(MEDIA_TOPOLOGIES, exist_ok=True)
        User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.charmm = Software.objects.create(name='Charmm', abbreviation='CH42')
        cls.amber = Software.objects.create(name='Amber', abbreviation='AM18')
        cls.namd = Software.objects.create(name='Namd', abbreviation='NM01')
        ff_file = SimpleUploadedFile('martini.zip', b'fake-zip-content')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0', ff_file=ff_file,
                                                    curator=User.objects.get(id=1))
        cls.forcefield.software.add(cls.gromacs) # the file fields are only actually saved once software is set
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=User.objects.get(id=1))
        cls.reference = Reference.objects.create(curator=User.objects.get(id=1), year=2015)

    # Minimal but well-formed .gro content so atnames() finds a "PO4" atom at the expected fixed-width column.
    GRO_CONTENT = 'title\n1\n{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n box\n'.format(1, 'POPC', 'PO4', 1, 0.0, 0.0,
                                                                                        0.0)

    def setUp(self):
        self.itp_file = self._create_file('ITP')
        self.gro_file = self._create_file('GRO', content=self.GRO_CONTENT)
        self.lipid_str = 'POPC - LIGP01010005 - PC(16:0/18:1(9Z))'

    def tearDown(self):
        self.itp_file.close()
        self.gro_file.close()

    def _base_data(self):
        return {
            'lipid': self.lipid.pk,
            'forcefield': self.forcefield.pk,
            'version': 'Wassenaar2015',
            'head': 'PO4',
            'reference': [self.reference.pk],
        }

    def _files(self, itp_name='popc.itp', gro_name='popc.gro'):
        return {
            'itp_file': SimpleUploadedFile(itp_name, self.itp_file.read()),
            'gro_file': SimpleUploadedFile(gro_name, self.gro_file.read()),
        }

    @patch('lipids.forms.gmxrun')
    def test_form_valid_with_gromacs_when_run_succeeds(self, mock_gmxrun):
        mock_gmxrun.return_value = (False, '123')
        data = self._base_data()
        data['software'] = [self.gromacs.pk]
        form = TopologyForm(data=data, files=self._files())
        self.assertTrue(form.is_valid())
        mock_gmxrun.assert_called_once()

    @patch('lipids.forms.gmxrun')
    def test_form_invalid_with_gromacs_when_run_fails(self, mock_gmxrun):
        mock_gmxrun.return_value = (True, '123')
        data = self._base_data()
        data['software'] = [self.gromacs.pk]
        form = TopologyForm(data=data, files=self._files())
        self.assertFalse(form.is_valid())
        self.assertIn('itp_file', form.errors)

    def test_form_invalid_with_namd(self):
        'Namd cannot be used to add topology files'
        data = self._base_data()
        data['software'] = [self.namd.pk]
        form = TopologyForm(data=data, files=self._files())
        self.assertFalse(form.is_valid())
        self.assertIn('itp_file', form.errors)

    def test_form_invalid_with_mismatched_extension(self):
        'A .itp file cannot be used with Amber'
        data = self._base_data()
        data['software'] = [self.amber.pk]
        form = TopologyForm(data=data, files=self._files())
        self.assertFalse(form.is_valid())
        self.assertIn('itp_file', form.errors)

    def test_form_invalid_when_version_already_used(self):
        Topology.objects.create(forcefield=self.forcefield, lipid=self.lipid, version='Wassenaar2015',
                                head='PO4', curator=User.objects.get(id=1))
        data = self._base_data()
        data['software'] = [self.gromacs.pk]
        with patch('lipids.forms.gmxrun', return_value=(False, '123')):
            form = TopologyForm(data=data, files=self._files())
            self.assertFalse(form.is_valid())
            self.assertIn('version', form.errors)

    def test_form_invalid_without_required_fields(self):
        form = TopologyForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['software', 'forcefield', 'lipid', 'itp_file', 'gro_file', 'version', 'head']:
            self.assertIn(field, form.errors)


class TopCommentFormTest(TestCase):

    def test_form_is_valid(self):
        form = TopCommentForm(data={'comment': 'Great topology!'})
        self.assertTrue(form.is_valid())

    def test_form_with_blank_comment_is_valid(self):
        'comment is blank=True on the model'
        form = TopCommentForm(data={'comment': ''})
        self.assertTrue(form.is_valid())


@override_settings(MEDIA_ROOT=MEDIA_ROOT) # Tests are run in a temporary media directory
class AdminFormsTest(TestCase):
    'Light smoke tests for the Django-admin-only ModelForms (fields = "__all__")'

    @classmethod
    def setUpClass(cls):
        os.makedirs(MEDIA_ROOT, exist_ok=True)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(MEDIA_ROOT)
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        os.makedirs(MEDIA_LIPIDS, exist_ok=True)
        shutil.copy(os.path.join(MEDIA_INIT, 'residuetypes.dat'), os.path.join(MEDIA_ROOT, 'residuetypes.dat'))
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        ff_file = SimpleUploadedFile('martini.zip', b'fake-zip-content')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0', ff_file=ff_file, curator=cls.user)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user)

    def test_lipid_admin_form_valid(self):
        img = SimpleUploadedFile('popc.png', self._png_bytes(), content_type='image/png')
        data = {'name': 'DPPC', 'lmid': 'LIGP01010564', 'com_name': 'PC(16:0/16:0)', 'search_name': 'DPPC',
                'core': 'Glycerophospholipids', 'main_class': 'Glycerophosphocholines',
                'sub_class': 'Diacylglycerophosphocholines', 'curator': self.user.pk, 'slug': 'dppc'}
        form = LipidAdminForm(data=data, files={'img': img})
        self.assertTrue(form.is_valid(), form.errors)

    def test_topology_admin_form_missing_data_is_invalid(self):
        form = TopologyAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_residue_list_admin_form_missing_data_is_invalid(self):
        form = ResidueListAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_top_comment_admin_form_missing_data_is_invalid(self):
        form = TopCommentAdminForm(data={})
        self.assertFalse(form.is_valid())

    def _png_bytes(self):
        buf = tempfile.NamedTemporaryFile(suffix='.png', delete=False, dir=MEDIA_ROOT)
        Image.new('RGB', (10, 10), 'white').save(buf, 'PNG')
        buf.close()
        with open(buf.name, 'rb') as f:
            return f.read()
