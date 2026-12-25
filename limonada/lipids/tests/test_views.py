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

# Django
from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

# Django apps
from forcefields.models import Forcefield, Software
from homepage.models import Reference

# local Django
from lipids.models import Lipid, Topology, TopComment
from lipids.views import li_index, lm_class, molsize


MEDIA_ROOT = os.path.join(tempfile.mkdtemp(), 'media')

# A minimal, well-formed .gro file (needed wherever a Topology's gro_file/itp_file get rendered/parsed).
GRO_CONTENT = 'title\n1\n{:>5}{:<5}{:>5}{:>5}{:8.3f}{:8.3f}{:8.3f}\n box\n'.format(1, 'POPC', 'PO4', 1, 0.0, 0.0, 0.0)


class MediaRootTestCase(TestCase):
    'Base class for tests that need a Topology with real itp_file/gro_file, isolated from the real media dir.'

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

    @classmethod
    def _create_topology(cls, forcefield, lipid, curator, software, version='Wassenaar2015'):
        topology = Topology.objects.create(
            forcefield=forcefield, lipid=lipid, version=version, head='PO4', curator=curator,
            itp_file=SimpleUploadedFile('%s.itp' % lipid.name, b'; topology\n'),
            gro_file=SimpleUploadedFile('%s.gro' % lipid.name, GRO_CONTENT.encode()))
        topology.software.add(software) # actually attaches the files, see Topology's m2m_changed signal
        return topology


class LmClassTest(TestCase):

    def test_returns_class_dict_and_hierarchy(self):
        lmclass, lmdict = lm_class()
        self.assertIn('category', lmclass)
        self.assertIn('FA', lmdict)
        self.assertTrue(any(name == 'FA' for name, line in lmclass['category']))


class LiIndexTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def test_returns_next_free_li_index_when_no_lipid_exists(self):
        liindex = li_index()
        self.assertIsInstance(liindex, dict)

    def test_increments_after_an_li_lipid_is_created(self):
        'For a 4-character class code, indexes are zero-padded to 6 digits: LI<grp>00<4-digit-number>'
        _, lmdict = lm_class()
        grp = next(name for name in lmdict if len(name) == 4 and name not in lm_class()[0])
        Lipid.objects.create(name='TEST', lmid='LI%s00001' % grp, com_name='Test lipid', curator=self.user)
        liindex = li_index()
        self.assertEqual(liindex[grp], 'LI%s00%04d' % (grp, 2))


class MolsizeTest(TestCase):
    'molsize() parses an MDL .mol file and returns the Y/X extent ratio.'

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir)

    def _write_mol(self, atoms):
        filename = os.path.join(self.tmpdir, 'test')
        with open('%s.mol' % filename, 'w') as f:
            f.write('molecule\n')
            f.write('  program\n')
            f.write('comment\n')
            f.write('%3d  0  0  0  0  0  0  0  0  0999 V2000\n' % len(atoms))
            for x, y, z in atoms:
                f.write('%10.4f%10.4f%10.4f C   0  0  0  0  0  0  0  0  0  0  0  0\n' % (x, y, z))
            f.write('M  END\n')
        return filename

    def test_returns_y_over_x_extent_ratio(self):
        filename = self._write_mol([(0.0, 0.0, 0.0), (2.0, 1.0, 0.0)])
        ratio = molsize(filename)
        self.assertAlmostEqual(ratio, 0.5)
        self.assertTrue(os.path.isfile('%s_rot.mol' % filename))


class GetLmClassViewTest(TestCase):

    def test_returns_children_of_a_known_class(self):
        response = self.client.get(reverse('load_lmclass'), {'classname': 'FA'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertTrue(any(entry['name'] == 'FA01' for entry in data))

    def test_returns_empty_list_for_unknown_class(self):
        response = self.client.get(reverse('load_lmclass'), {'classname': 'ZZZZ'})
        self.assertEqual(simplejson.loads(response.content), [])


class GetLiIndexViewTest(TestCase):

    def test_returns_index_for_each_requested_class(self):
        response = self.client.get(reverse('load_liindex'),
                                    {'mainclass': 'ZZ', 'subclass': 'ZZZZ', 'l4class': 'ZZZZZZ'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertEqual(set(data.keys()), {'mainclass', 'subclass', 'l4class'})


class GetSoftVersionListViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        Software.objects.create(name='Gromacs', version='2020', abbreviation='GR51', order='1')
        Software.objects.create(name='Charmm', version='42', abbreviation='CH42', order='2')

    def test_filters_software_by_abbreviation_prefix(self):
        response = self.client.post(reverse('load_svlist'), {'software': simplejson.dumps('GR')})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['version'], '2020')

    def test_empty_software_returns_no_versions(self):
        response = self.client.post(reverse('load_svlist'), {'software': simplejson.dumps('')})
        self.assertEqual(simplejson.loads(response.content), [])


class GetFfListViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', version='2020', abbreviation='GR51', order='1')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.gromacs)

    def test_or_operator_returns_matching_forcefields(self):
        response = self.client.post(reverse('load_fflist'), {
            'software': simplejson.dumps('GR'), 'version': simplejson.dumps([self.gromacs.id]), 'operator': 'OR'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['name'], 'martini 2.0')

    def test_and_operator_with_all_software_returns_all_forcefields(self):
        response = self.client.post(reverse('load_fflist'), {
            'software': simplejson.dumps('NA'), 'version': simplejson.dumps([self.gromacs.id]), 'operator': 'AND'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data), 1)


class LipListViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.popc = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                        core='Glycerophospholipids', main_class='Glycerophosphocholines',
                                        curator=cls.user, slug='ligp01010005')
        cls.dppc = Lipid.objects.create(name='DPPC', lmid='LIGP01010564', com_name='PC(16:0/16:0)',
                                        core='Glycerophospholipids', main_class='Glycerophosphocholines',
                                        curator=cls.user, slug='ligp01010564')

    def test_list_renders(self):
        response = self.client.get(reverse('liplist'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_objects'].paginator.count, 2)

    def test_filter_by_lipidid(self):
        response = self.client.get(reverse('liplist'), {'lipidid': str(self.popc.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.popc])

    def test_filter_by_curator(self):
        other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        Lipid.objects.create(name='CHOL', lmid='LIST01010001', com_name='Cholesterol', core='Sterol Lipids',
                             main_class='Sterols', curator=other, slug='list01010001')
        response = self.client.get(reverse('liplist'), {'curator': str(self.user.id)})
        self.assertEqual(response.context['page_objects'].paginator.count, 2)

    def test_sort_by_name_descending(self):
        response = self.client.get(reverse('liplist'), {'sort': 'name', 'dir': 'des'})
        names = [lip.name for lip in response.context['page_objects'].object_list]
        self.assertEqual(names, sorted(names, reverse=True))

    def test_per_page_is_restricted_to_allowed_values(self):
        response = self.client.get(reverse('liplist'), {'per_page': '999'})
        self.assertEqual(response.context['per_page'], 25)


class LipCreateViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('lipcreate'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_get_renders_empty_forms(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('lipcreate'))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context['form_add'].instance.pk)

    def test_add_valid_lipid_redirects_to_list(self):
        self.client.login(username='john', password='johnpassword')
        data = {
            # core/main_class use the short LipidMaps codes; the view resolves them via lm_class() ('GP' ->
            # 'Glycerophospholipids [GP]', 'GP01' -> 'Glycerophosphocholines [GP01]').
            'add': '1', 'imgpath': '', 'name': 'POPC', 'lmid': 'LIGP01010005', 'core': 'GP', 'main_class': 'GP01',
            'sub_class': '', 'l4_class': '',
            'com_name': 'PC(16:0/18:1(9Z))', 'sys_name': '', 'iupac_name': '', 'formula': '', 'pubchem_cid': '',
        }
        response = self.client.post(reverse('lipcreate'), data)
        self.assertRedirects(response, reverse('liplist'))
        self.assertTrue(Lipid.objects.filter(name='POPC').exists())
        lipid = Lipid.objects.get(name='POPC')
        self.assertEqual(lipid.curator, self.user)
        self.assertEqual(lipid.search_name, 'POPC - LIGP01010005 - PC(16:0/18:1(9Z))')

    def test_add_invalid_lipid_does_not_redirect(self):
        self.client.login(username='john', password='johnpassword')
        data = {'add': '1', 'imgpath': '', 'name': 'popc'} # lowercase name is invalid
        response = self.client.post(reverse('lipcreate'), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Lipid.objects.filter(name__iexact='popc').exists())


class LipUpdateViewTest(TestCase):
    """cls.lipid is (re)built in setUp(), not setUpTestData(): under Django 2.2, setUpTestData objects are a
    single Python instance shared (unrefreshed) across every test method in the class, so a test that mutates
    and refresh_from_db()s it (test_curator_can_update changes `slug`) would otherwise leak stale in-memory
    state into whichever test happens to run next.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')

    def setUp(self):
        self.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                          core='Glycerophospholipids', main_class='Glycerophosphocholines',
                                          curator=self.user, slug='popclmgp01010005')

    def test_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('lipupdate', args=[self.lipid.slug]))
        self.assertRedirects(response, reverse('homepage'))

    def test_curator_can_update(self):
        self.client.login(username='john', password='johnpassword')
        data = {
            'imgpath': '', 'name': 'POPC', 'lmid': 'LIGP01010005', 'core': 'Glycerophospholipids',
            'main_class': 'Glycerophosphocholines', 'sub_class': '', 'l4_class': '',
            'com_name': 'PC(16:1/18:1(9Z))', 'sys_name': '', 'iupac_name': '', 'formula': '', 'pubchem_cid': '',
        }
        response = self.client.post(reverse('lipupdate', args=[self.lipid.slug]), data)
        self.assertRedirects(response, reverse('liplist'))
        self.lipid.refresh_from_db()
        self.assertEqual(self.lipid.com_name, 'PC(16:1/18:1(9Z))')

    def test_unknown_slug_redirects_to_list(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('lipupdate', args=['doesnotexist']))
        self.assertRedirects(response, reverse('liplist'))


class LipDetailViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         core='Glycerophospholipids', main_class='Glycerophosphocholines',
                                         curator=cls.user, slug='popclmgp01010005')

    def test_detail_renders_with_topologies_in_context(self):
        response = self.client.get(reverse('lipdetail', args=[self.lipid.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['tops']), [])
        self.assertTrue(response.context['lipids'])


class LipDeleteViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')

    def setUp(self):
        self.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                          core='Glycerophospholipids', main_class='Glycerophosphocholines',
                                          curator=self.user, slug='popc')

    def test_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('lipdelete', args=[self.lipid.slug]))
        self.assertRedirects(response, reverse('homepage'))

    def test_curator_can_delete(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('lipdelete', args=[self.lipid.slug]))
        self.assertRedirects(response, reverse('liplist'))
        self.assertFalse(Lipid.objects.filter(pk=self.lipid.pk).exists())

    def test_get_confirms_deletion(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('lipdelete', args=[self.lipid.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'lipids/lip_delete.html')


class LipAutocompleteViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.popc = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                        core='Glycerophospholipids', main_class='Glycerophosphocholines',
                                        curator=cls.user, search_name='POPC - LIGP01010005 - PC(16:0/18:1(9Z))')
        Lipid.objects.create(name='DPPC', lmid='LIGP01010564', com_name='PC(16:0/16:0)',
                             core='Glycerophospholipids', main_class='Glycerophosphocholines', curator=cls.user,
                             search_name='DPPC - LIGP01010564 - PC(16:0/16:0)')

    def test_filters_by_query(self):
        response = self.client.get(reverse('lipid-autocomplete'), {'q': 'POPC'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['id'], str(self.popc.id))


class TopListViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.gromacs)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user, slug='ligp01010005')
        cls.topology = cls._create_topology(cls.forcefield, cls.lipid, cls.user, cls.gromacs)

    def test_list_renders(self):
        response = self.client.get(reverse('toplist'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_objects'].paginator.count, 1)

    def test_filter_by_forcefield(self):
        response = self.client.get(reverse('toplist'), {'forcefield': str(self.forcefield.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.topology])

    def test_filter_by_topid(self):
        response = self.client.get(reverse('toplist'), {'topid': str(self.topology.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.topology])


class TopDetailViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.curator = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0', forcefield_type='AA',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.curator)
        cls.forcefield.software.add(cls.gromacs)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.curator, slug='ligp01010005')
        cls.topology = cls._create_topology(cls.forcefield, cls.lipid, cls.curator, cls.gromacs)

    def test_detail_renders(self):
        response = self.client.get(reverse('topdetail', args=[self.topology.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['comments']), [])

    def test_unknown_pk_raises_because_the_view_returns_no_response(self):
        """TopDetail() has no `else` branch: for an unknown pk it implicitly returns None. The @never_cache
        decorator tries to patch headers on that None before Django's own "must return HttpResponse" check
        ever runs, so the concrete symptom is an AttributeError. This documents that existing gap.
        """
        with self.assertRaises(AttributeError):
            self.client.get(reverse('topdetail', args=[9999]))

    def test_authenticated_user_can_comment_and_curator_is_notified(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('topdetail', args=[self.topology.pk]), {'comment': 'Nice work!'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(TopComment.objects.filter(topology=self.topology, comment='Nice work!').exists())
        self.assertEqual(len(mail.outbox), 1)

    def test_curator_commenting_on_own_topology_sends_no_email(self):
        self.client.login(username='paul', password='paulpassword')
        self.client.post(reverse('topdetail', args=[self.topology.pk]), {'comment': 'My own comment'})
        self.assertEqual(len(mail.outbox), 0)


class TopCreateUpdateDeletePermissionTest(MediaRootTestCase):
    """The file-upload-heavy create/update flows also run external MD software wrappers (mocked separately
    in test_forms.py), so only URL-reachability, auth and ownership behaviour are exercised here.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.gromacs)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user, slug='ligp01010005')
        cls.topology = cls._create_topology(cls.forcefield, cls.lipid, cls.user, cls.gromacs)

    def test_topcreate_requires_login(self):
        response = self.client.get(reverse('topcreate'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_topcreate_get_renders_empty_form_when_authenticated(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('topcreate'))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context['form'].instance.pk)

    def test_topupdate_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('topupdate', args=[self.topology.pk]))
        self.assertRedirects(response, reverse('homepage'))

    def test_topupdate_unknown_pk_redirects_to_list(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('topupdate', args=[9999]))
        self.assertRedirects(response, reverse('toplist'))

    def test_topdelete_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('topdelete', args=[self.topology.pk]))
        self.assertRedirects(response, reverse('homepage'))

    def test_topdelete_curator_can_delete(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('topdelete', args=[self.topology.pk]))
        self.assertRedirects(response, reverse('toplist'))
        self.assertFalse(Topology.objects.filter(pk=self.topology.pk).exists())


class TopAutocompleteViewTest(MediaRootTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.gromacs)
        cls.lipid = Lipid.objects.create(name='POPC', lmid='LIGP01010005', com_name='PC(16:0/18:1(9Z))',
                                         curator=cls.user, slug='ligp01010005')
        cls.topology = cls._create_topology(cls.forcefield, cls.lipid, cls.user, cls.gromacs)

    def test_filters_by_version(self):
        response = self.client.get(reverse('topology-autocomplete'), {'q': 'Wassenaar'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)
