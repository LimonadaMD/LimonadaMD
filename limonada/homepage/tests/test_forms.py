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
from unittest.mock import Mock, patch

# Django
from django.test import TestCase

# local Django
from homepage.forms import AuthorAdminForm, AuthorsForm, AuthorsListAdminForm, DoiForm, MailForm, \
    ReferenceAdminForm, ReferenceForm, SelectForm


class DoiFormTest(TestCase):

    @patch('homepage.models.requests.get')
    def test_valid_doi_is_accepted(self, mock_get):
        mock_get.return_value = Mock(raise_for_status=Mock())
        form = DoiForm(data={'doisearch': '10.1021/jp101759q'})
        self.assertTrue(form.is_valid())

    @patch('homepage.models.requests.get')
    def test_unresolvable_doi_is_rejected(self, mock_get):
        import requests
        mock_get.side_effect = requests.exceptions.RequestException()
        form = DoiForm(data={'doisearch': '10.0000/does-not-exist'})
        self.assertFalse(form.is_valid())


class ReferenceFormTest(TestCase):
    'doi is redeclared as a plain CharField on this form, so it does not trigger validate_doi (no network call).'

    def test_valid_data(self):
        form = ReferenceForm(data={'refid': 'Klauda2010b', 'title': 'A title', 'journal': 'A journal',
                                   'volume': '', 'year': '2010', 'doi': ''})
        self.assertTrue(form.is_valid())

    def test_missing_required_fields_is_invalid(self):
        form = ReferenceForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['refid', 'title', 'journal', 'year']:
            self.assertIn(field, form.errors)


class AuthorsFormTest(TestCase):

    def test_valid_data(self):
        form = AuthorsForm(data={'authors': 'Klauda Jeffery, Larsson Erik'})
        self.assertTrue(form.is_valid())

    def test_missing_authors_is_invalid(self):
        form = AuthorsForm(data={})
        self.assertFalse(form.is_valid())


class SelectFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional'
        form = SelectForm(data={})
        self.assertTrue(form.is_valid())

    def test_year_before_1950_is_invalid(self):
        form = SelectForm(data={'year': '1949'})
        self.assertFalse(form.is_valid())


class MailFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional (curation is a plain BooleanField, defaults to False when absent)'
        form = MailForm(data={})
        self.assertTrue(form.is_valid())

    def test_full_data_is_valid(self):
        form = MailForm(data={'subject': 'Hi', 'comment': 'Please review', 'curation': 'on'})
        self.assertTrue(form.is_valid())
        self.assertTrue(form.cleaned_data['curation'])


class AdminFormsTest(TestCase):

    def test_reference_admin_form_missing_data_is_invalid(self):
        form = ReferenceAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_author_admin_form_missing_data_is_invalid(self):
        form = AuthorAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_authors_list_admin_form_missing_data_is_invalid(self):
        form = AuthorsListAdminForm(data={})
        self.assertFalse(form.is_valid())
