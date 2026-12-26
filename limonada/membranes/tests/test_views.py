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
import simplejson

# Django
from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

# Django apps
from forcefields.models import Forcefield, Software
from lipids.models import Lipid, Topology

# local Django
from limonada.testcase import MediaRootTestCase
from properties.models import LI_Property
from membranes.models import Membrane, MembraneDoi, MembraneProt, MembraneTag, MembraneTopol, TopolComposition


class MembranesTestCase(MediaRootTestCase):
    'Base class for tests that need a MembraneTopol with real files, isolated from the real media dir.'

    @classmethod
    def _create_membranetopol(cls, software, forcefield, curator, name='DPPC bilayer', with_compo_file=True):
        instance = MembraneTopol(name=name, software=software, forcefield=forcefield, temperature=310,
                                 equilibration=100, curator=curator)
        if with_compo_file:
            instance.compo_file = SimpleUploadedFile('compo.txt', b'POPC 128\n')
        instance.save()
        return instance


class MemListViewTest(MembranesTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software)

    def setUp(self):
        self.membranetopol = self._create_membranetopol(self.software, self.forcefield, self.user)

    def test_list_renders(self):
        response = self.client.get(reverse('memlist'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['page_objects'].paginator.count, 1)

    def test_filter_by_forcefield(self):
        response = self.client.get(reverse('memlist'), {'forcefield': str(self.forcefield.id)})
        self.assertEqual(list(response.context['page_objects'].object_list), [self.membranetopol])

    def test_filter_by_curator(self):
        other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        self._create_membranetopol(self.software, self.forcefield, other, name='POPE bilayer')
        response = self.client.get(reverse('memlist'), {'curator': str(self.user.id)})
        self.assertEqual(response.context['page_objects'].paginator.count, 1)

    def test_per_page_is_restricted_to_allowed_values(self):
        response = self.client.get(reverse('memlist'), {'per_page': '999'})
        self.assertEqual(response.context['per_page'], 25)


class MemDetailViewTest(MembranesTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.curator = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0', forcefield_type='CG',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.curator)
        cls.forcefield.software.add(cls.software)

    def setUp(self):
        self.membranetopol = self._create_membranetopol(self.software, self.forcefield, self.curator)

    def test_detail_renders(self):
        response = self.client.get(reverse('memdetail', args=[self.membranetopol.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['rep'], 'spacefill') # CG forcefield uses spacefill representation

    def test_pages_without_compo_file_render(self):
        no_compo = self._create_membranetopol(self.software, self.forcefield, self.curator, name='No compo',
                                               with_compo_file=False)
        for url in (reverse('memdetail', args=[no_compo.pk]), reverse('memlist')):
            self.assertContains(self.client.get(url), 'No compo')

    def test_contact_form_of_a_property_renders(self):
        prop = LI_Property.objects.create(prop='APL', membranetopol=self.membranetopol, index=1,
                                          curator=self.curator, search_name='LIM1_APL-1')
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('mail'), {'propid': prop.pk})
        self.assertContains(response, 'property entry (LIM1_APL-1)')

    def test_authenticated_user_can_comment_and_curator_is_notified(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('memdetail', args=[self.membranetopol.pk]), {'comment': 'Nice!'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([m.to for m in mail.outbox], [['mccartney@thebeatles.com']])

    def test_curator_commenting_sends_no_email(self):
        self.client.login(username='paul', password='paulpassword')
        self.client.post(reverse('memdetail', args=[self.membranetopol.pk]), {'comment': 'My own'})
        self.assertEqual(len(mail.outbox), 0)


class MemDeleteViewTest(MembranesTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software)

    def setUp(self):
        # built fresh per test since test_curator_can_delete deletes it
        self.membranetopol = self._create_membranetopol(self.software, self.forcefield, self.user)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse('memdelete', args=[self.membranetopol.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('memdelete', args=[self.membranetopol.pk]))
        self.assertRedirects(response, reverse('homepage'))

    def test_curator_can_delete(self):
        self.membranetopol.membrane = Membrane.objects.create(name='LIM1')
        self.membranetopol.save()
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('memdelete', args=[self.membranetopol.pk]))
        self.assertRedirects(response, reverse('memlist'))
        self.assertFalse(MembraneTopol.objects.filter(pk=self.membranetopol.pk).exists())

    def test_delete_without_membrane(self):
        self.assertIsNone(self.membranetopol.membrane)
        self.client.login(username='john', password='johnpassword')
        response = self.client.post(reverse('memdelete', args=[self.membranetopol.pk]))
        self.assertRedirects(response, reverse('memlist'))


class MemCreateUpdatePermissionTest(MembranesTestCase):
    """MemCreate/MemUpdate run a full membrane-composition analysis pipeline on real uploaded files (via
    membraneanalysis(), itself covered indirectly through membranes/tests/test_functions.py), so only
    URL-reachability, auth and ownership behaviour are exercised here -- mirroring the same bounded scope
    used for lipids' TopCreate/TopUpdate.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.other = User.objects.create_user('paul', 'mccartney@thebeatles.com', 'paulpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software)

    def setUp(self):
        self.membranetopol = self._create_membranetopol(self.software, self.forcefield, self.user)

    def test_memcreate_requires_login(self):
        response = self.client.get(reverse('memcreate'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_memcreate_get_renders_when_authenticated(self):
        self.client.login(username='john', password='johnpassword')
        response = self.client.get(reverse('memcreate'))
        self.assertEqual(response.status_code, 200)

    def test_memupdate_requires_login(self):
        response = self.client.get(reverse('memupdate', args=[self.membranetopol.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_memupdate_non_curator_is_redirected_home(self):
        self.client.login(username='paul', password='paulpassword')
        response = self.client.get(reverse('memupdate', args=[self.membranetopol.pk]))
        self.assertRedirects(response, reverse('homepage'))


class MembraneTopolAutocompleteViewTest(MembranesTestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.software = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.forcefield = Forcefield.objects.create(name='martini 2.0',
                                                    ff_file=SimpleUploadedFile('martini.zip', b'x'),
                                                    curator=cls.user)
        cls.forcefield.software.add(cls.software)

    def setUp(self):
        self.membranetopol = self._create_membranetopol(self.software, self.forcefield, self.user)
        self.membranetopol.search_name = 'DPPC bilayer'
        self.membranetopol.save()

    def test_filters_by_query(self):
        response = self.client.get(reverse('membranetopol-autocomplete'), {'q': 'DPPC'})
        self.assertEqual(response.status_code, 200)
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class MembraneAutocompleteViewTest(TestCase):

    def test_filters_by_name(self):
        Membrane.objects.create(name='LIM1')
        Membrane.objects.create(name='LIM2')
        response = self.client.get(reverse('membrane-autocomplete'), {'q': 'LIM1'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class MembraneProtAutocompleteViewTest(TestCase):

    def test_filters_by_prot(self):
        MembraneProt.objects.create(prot='GPCR')
        MembraneProt.objects.create(prot='Kinase')
        response = self.client.get(reverse('prot-autocomplete'), {'q': 'GPCR'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class MembraneDoiAutocompleteViewTest(TestCase):

    def test_always_returns_empty_results(self):
        'MembraneDoiAutocomplete.get_queryset() always returns .none(): dois are create-only, never searched.'
        MembraneDoi.objects.create(doi='10.5281/zenodo.4424934')
        response = self.client.get(reverse('doi-autocomplete'), {'q': '10.5281'})
        data = simplejson.loads(response.content)
        self.assertEqual(data['results'], [])


class MembraneTagAutocompleteViewTest(TestCase):

    def test_filters_by_tag(self):
        MembraneTag.objects.create(tag='plasma membrane')
        MembraneTag.objects.create(tag='ER membrane')
        response = self.client.get(reverse('tag-autocomplete'), {'q': 'plasma'})
        data = simplejson.loads(response.content)
        self.assertEqual(len(data['results']), 1)


class GetLipTopsViewTest(MembranesTestCase):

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

    def test_returns_topologies_for_lipid_and_forcefield(self):
        response = self.client.get(reverse('getliptops'),
                                    {'lip': str(self.lipid.id), 'ff': str(self.forcefield.id), 'soft': ''})
        data = simplejson.loads(response.content)
        self.assertEqual(data, [{'value': self.topology.id, 'name': 'Wassenaar2015'}])

    def test_missing_lipid_returns_empty_list(self):
        response = self.client.get(reverse('getliptops'), {'lip': '', 'ff': str(self.forcefield.id), 'soft': ''})
        self.assertEqual(simplejson.loads(response.content), [])


class GetFilesViewTest(TestCase):

    def test_without_known_membrane_is_not_found(self):
        for params in ({}, {'memid': ''}, {'memid': '9999'}, {'memid': 'abc'}):
            self.assertEqual(self.client.get(reverse('getfiles'), params).status_code, 404)
