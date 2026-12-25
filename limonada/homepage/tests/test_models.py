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
import datetime
from unittest.mock import Mock, patch

# Django
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

# local Django
from homepage.models import Author, AuthorsList, Reference, validate_doi, validate_year


class ValidateYearTest(TestCase):

    def test_year_before_1950_is_invalid(self):
        with self.assertRaises(ValidationError):
            validate_year(1949)

    def test_year_after_current_year_is_invalid(self):
        with self.assertRaises(ValidationError):
            validate_year(datetime.datetime.now().year + 1)

    def test_current_year_is_valid(self):
        validate_year(datetime.datetime.now().year) # does not raise


class ValidateDoiTest(TestCase):

    @patch('homepage.models.requests.get')
    def test_valid_doi_does_not_raise(self, mock_get):
        mock_get.return_value = Mock(raise_for_status=Mock())
        validate_doi('10.1021/jp101759q')

    @patch('homepage.models.requests.get')
    def test_unresolvable_doi_raises(self, mock_get):
        import requests
        mock_get.side_effect = requests.exceptions.RequestException()
        with self.assertRaises(ValidationError):
            validate_doi('10.0000/does-not-exist')


class ReferenceModelTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def test_object_name_is_refid(self):
        ref = Reference.objects.create(refid='Klauda2010b', curator=self.user, year=2010)
        self.assertEqual(str(ref), 'Klauda2010b')

    def test_get_absolute_url(self):
        ref = Reference.objects.create(refid='Klauda2010b', curator=self.user, year=2010)
        self.assertEqual(ref.get_absolute_url(), '/references/')

    def test_refid_is_unique(self):
        Reference.objects.create(refid='Klauda2010b', curator=self.user, year=2010)
        with self.assertRaises(IntegrityError):
            Reference.objects.create(refid='Klauda2010b', curator=self.user, year=2011)


class AuthorModelTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')

    def test_object_name_is_fullname(self):
        author = Author.objects.create(fullname='Klauda Jeffery', given='Jeffery', familly='Klauda',
                                       curator=self.user)
        self.assertEqual(str(author), 'Klauda Jeffery')

    def test_fullname_is_unique(self):
        Author.objects.create(fullname='Klauda Jeffery', given='Jeffery', familly='Klauda', curator=self.user)
        with self.assertRaises(IntegrityError):
            Author.objects.create(fullname='Klauda Jeffery', given='J.', familly='Klauda', curator=self.user)


class AuthorsListModelTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.reference = Reference.objects.create(refid='Klauda2010b', curator=cls.user, year=2010)
        cls.author = Author.objects.create(fullname='Klauda Jeffery', given='Jeffery', familly='Klauda',
                                           curator=cls.user)

    def test_object_name_is_author_fullname(self):
        entry = AuthorsList.objects.create(reference=self.reference, author=self.author, position=1)
        self.assertEqual(str(entry), 'Klauda Jeffery')

    def test_reference_on_delete_cascade(self):
        AuthorsList.objects.create(reference=self.reference, author=self.author, position=1)
        self.reference.delete()
        self.assertEqual(AuthorsList.objects.count(), 0)
