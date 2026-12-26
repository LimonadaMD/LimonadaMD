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
import io
import os
import shutil
import tempfile
import zipfile

# Django
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

# Django apps
from forcefields.models import Forcefield, Software
from homepage.models import Reference
from lipids.models import Lipid, Topology
from membranes.models import MembraneTopol
from properties.functions import bokeh_data
from properties.models import LI_Property


def zip_file(name):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr('ff/x.itp', '')
    return SimpleUploadedFile(name, buf.getvalue())


class OtherUsersDataTest(TestCase):
    """ A logged-in user must not be able to damage the entries of the others. """

    def setUp(self):
        # The views use both MEDIA_ROOT and paths relative to the working directory
        root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, root)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(root)
        os.makedirs('media/tmp')
        media = override_settings(MEDIA_ROOT=os.path.join(root, 'media'))
        media.enable()
        self.addCleanup(media.disable)

        self.john = User.objects.create_user('john', 'john@example.org', 'x')
        self.paul = User.objects.create_user('paul', 'paul@example.org', 'x')
        self.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        self.charmm = Software.objects.create(name='Charmm', abbreviation='CH42')
        self.ff = self.create_ff('johnff', self.john)
        self.membrane = MembraneTopol.objects.create(
            name='DPPC', software=self.gromacs, forcefield=self.ff, temperature=310, equilibration=100,
            curator=self.john, compo_file=SimpleUploadedFile('c.txt', b'POPC 128\n'))
        self.prop = LI_Property.objects.create(
            prop='APL', membranetopol=self.membrane, index=1, curator=self.john, search_name='LIM1_APL-1',
            data_file=SimpleUploadedFile('d.xvg', b'0 1\n1 2\n'))
        self.ref = Reference.objects.create(refid='Klauda2010b', title='T', curator=self.john, year=2010)
        self.client.force_login(self.paul)

    def create_ff(self, name, curator):
        ff = Forcefield.objects.create(name=name, curator=curator)
        ff.software.add(self.gromacs)
        ff.ff_file = zip_file('a.zip')
        ff.mdp_file = zip_file('b.zip')
        ff.save()
        return ff

    def test_hidden_path_outside_tmp_is_refused(self):
        victim = self.prop.data_file.name
        for path in [victim, 'tmp/../' + victim, self.prop.data_file.path]:
            response = self.client.post(reverse('propcreate'), {
                'prop': 'APL', 'membranetopol': self.membrane.pk, 'xvgpath': path})
            self.assertEqual(response.status_code, 400)
            self.assertTrue(os.path.isfile(self.prop.data_file.path))

    def test_hidden_path_inside_tmp_is_accepted(self):
        with open('media/tmp/d.xvg', 'w') as f:
            f.write('0 1\n1 2\n')
        response = self.client.post(reverse('propcreate'), {
            'prop': 'APL', 'membranetopol': self.membrane.pk, 'xvgpath': 'tmp/d.xvg'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(LI_Property.objects.filter(curator=self.paul).count(), 1)
        self.assertFalse(os.path.isfile('media/tmp/d.xvg'))

    def test_membrane_hidden_fields_are_refused(self):
        self.client.force_login(self.john)
        for url in [reverse('memcreate'), reverse('memupdate', args=[self.membrane.pk])]:
            for fields in [{'rand': '..'}, {'rand': '1', 'fname': '../a'}, {'rand': '1', 'extension': '/../a'}]:
                data = {'add': '1', 'mempath': '', 'otherpath': '', 'forcefield': self.ff.pk}
                data.update(fields)
                self.assertEqual(self.client.post(url, data).status_code, 400)

    def test_missing_forcefield_shows_the_form_again(self):
        self.client.force_login(self.john)
        for url in (reverse('memcreate'), reverse('memupdate', args=[self.membrane.pk])):
            for button in ('add', 'analyze'):
                for forcefield in ({}, {'forcefield': ''}, {'forcefield': 'abc'}, {'forcefield': '9999'}):
                    data = {button: '1', 'mempath': '', 'otherpath': '', 'form-TOTAL_FORMS': '1',
                            'form-INITIAL_FORMS': '0', 'mem_file': SimpleUploadedFile('m.gro', b'x')}
                    data.update(forcefield)
                    with self.subTest(url=url, button=button, forcefield=forcefield):
                        response = self.client.post(url, data)
                        self.assertEqual(response.status_code, 200)
                        self.assertIn('forcefield', response.context['topform'].errors)
        self.assertEqual(MembraneTopol.objects.count(), 1)

    def test_only_the_curator_deletes_a_property(self):
        url = reverse('propdelete', args=[self.prop.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(LI_Property.objects.exists())
        self.client.force_login(self.john)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(LI_Property.objects.exists())

    def test_only_the_curator_changes_a_reference(self):
        data = {'authors': 'Klauda Jeffery', 'refid': 'Klauda2010b', 'title': 'New', 'journal': 'J', 'year': '2010'}
        update, delete = [reverse(name, args=[self.ref.pk]) for name in ('refupdate', 'refdelete')]
        self.client.post(update, data)
        self.assertEqual(self.client.post(delete).status_code, 404)
        self.ref.refresh_from_db()
        self.assertEqual(self.ref.title, 'T')
        self.client.force_login(self.john)
        self.client.post(update, data)
        self.ref.refresh_from_db()
        self.assertEqual(self.ref.title, 'New')
        self.client.post(delete)
        self.assertFalse(Reference.objects.exists())

    def test_forcefield_software_change_keeps_the_other_forcefields(self):
        ff = self.create_ff('paulff', self.paul)
        old = [ff.ff_file.path, ff.mdp_file.path]
        url = reverse('ffupdate', args=[ff.pk])
        page = self.client.get(url)
        response = self.client.post(url, {
            'name': 'paulff', 'forcefield_type': 'AA', 'software': [self.charmm.pk], 'reference': [self.ref.pk],
            'ffpath': page.context['ffpath'], 'mdppath': page.context['mdppath']})
        self.assertEqual(response.status_code, 302)
        ff.refresh_from_db()
        self.assertTrue(os.path.isfile(ff.ff_file.path))
        self.assertTrue(os.path.isfile(self.ff.ff_file.path))
        self.assertEqual([os.path.isfile(path) for path in old], [False, False])

    def test_topology_version_change_keeps_the_other_versions(self):
        lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', curator=self.john)
        tops = []
        for version, curator in [('v1', self.john), ('.', self.paul)]:
            top = Topology.objects.create(forcefield=self.ff, lipid=lipid, version=version, head='P', curator=curator)
            top.software.add(self.gromacs)
            top.itp_file = SimpleUploadedFile('a.itp', b'[ moleculetype ]\nPOPC 3\n[ atoms ]\n1 P 1 POPC P 1 0 31\n')
            top.gro_file = SimpleUploadedFile('a.gro', b't\n1\n    1POPC     P    1   0.000   0.000   0.000\n1 1 1\n')
            top.save()
            tops.append(top)
        url = reverse('topupdate', args=[tops[1].pk])
        page = self.client.get(url)
        response = self.client.post(url, {
            'software': [self.gromacs.pk], 'forcefield': self.ff.pk, 'lipid': lipid.pk, 'version': 'v2', 'head': 'P',
            'reference': [self.ref.pk], 'itppath': page.context['itppath'], 'gropath': page.context['gropath']})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(os.path.isfile(tops[0].itp_file.path))
        self.assertFalse(os.path.isfile(tops[1].itp_file.path))

    def test_slash_in_a_name_stays_in_the_directory(self):
        self.create_ff('../Gromacs/johnff', self.paul)
        self.assertTrue(os.path.isfile(self.ff.ff_file.path))

    def test_any_number_of_columns_is_plotted(self):
        for rows in (1, 2):
            for columns in (1, 2, 3, 11, 12, 300):
                with open('media/tmp/d.xvg', 'w') as f:
                    f.write((' '.join(['1.0'] * columns) + '\n') * rows)
                self.assertTrue(bokeh_data('tmp/d.xvg')[0])

    def test_unusual_text_is_plotted(self):
        with open('media/tmp/d.xvg', 'wb') as f:
            f.write(b'@TYPE \n@ title "\xe9t\xe9"\n0 1\n1 2\n')
        self.assertTrue(bokeh_data('tmp/d.xvg')[0])


class ListParametersTest(TestCase):

    def test_invalid_values_are_ignored(self):
        params = ('per_page', 'page', 'curator', 'ffid', 'topid', 'memid', 'propid', 'id', 'software', 'softversion',
                  'forcefield', 'forcefield_type', 'lipid', 'lipids', 'lipidid', 'tags', 'prots', 'author', 'year',
                  'category', 'main_class', 'sub_class', 'l4_class', 'sort')
        for name in ('fflist', 'reflist', 'liplist', 'toplist', 'memlist', 'proplist'):
            for param in params:
                with self.subTest(name=name, param=param):
                    self.assertEqual(self.client.get(reverse(name), {param: 'abc'}).status_code, 200)

    def test_unknown_curator_has_no_entry(self):
        for name in ('fflist', 'liplist', 'toplist', 'memlist'):
            response = self.client.get(reverse(name), {'curator': '9999'})
            self.assertEqual(response.context['page_objects'].paginator.count, 0)
