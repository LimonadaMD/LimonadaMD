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
import zipfile

# Django
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

# Django apps
from homepage.models import Reference

# local Django
from forcefields.forms import FfCommentAdminForm, FfCommentForm, ForcefieldAdminForm, ForcefieldForm, \
    SelectForcefieldForm
from forcefields.models import Forcefield, Software


def make_zip_bytes(names=('forcefield/forcefield.itp',)):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as zf:
        for name in names:
            zf.writestr(name, 'content')
    return buf.getvalue()


class SelectForcefieldFormTest(TestCase):

    def test_empty_form_is_valid(self):
        'All fields are optional'
        form = SelectForcefieldForm(data={})
        self.assertTrue(form.is_valid())


class ForcefieldFormTest(TestCase):
    """Deliberately does NOT override MEDIA_ROOT: ForcefieldForm.clean() writes the uploaded ff_file/mdp_file
    through default_storage (which honours settings.MEDIA_ROOT) but then re-opens it via a hardcoded
    os.path.join('media/', path) to validate it as a zip -- ignoring settings.MEDIA_ROOT entirely. Overriding
    MEDIA_ROOT here would make the write and the read land in two different directories and the read would
    always 404. So this test intentionally uses the project's real (already git-tracked) media/tmp/
    directory, and cleans up the 'clean_*.zip' files clean() leaves behind (the view layer never does, which
    is itself a small resource-leak bug worth noting separately).
    """

    CLEAN_ZIP_PATH = os.path.join('media', 'tmp', 'clean_ff.zip')

    def tearDown(self):
        if os.path.isfile(self.CLEAN_ZIP_PATH):
            os.remove(self.CLEAN_ZIP_PATH)

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('john', 'lennon@thebeatles.com', 'johnpassword')
        cls.gromacs = Software.objects.create(name='Gromacs', abbreviation='GR51')
        cls.namd = Software.objects.create(name='Namd', abbreviation='NM01')
        cls.reference = Reference.objects.create(curator=cls.user, year=2015)

    def _base_data(self):
        return {
            'name': 'martini 2.0', 'forcefield_type': 'AA', 'software': [self.gromacs.pk], 'description': '',
            'reference': [self.reference.pk],
        }

    def test_valid_zip_is_accepted(self):
        ff_file = SimpleUploadedFile('ff.zip', make_zip_bytes())
        form = ForcefieldForm(data=self._base_data(), files={'ff_file': ff_file})
        self.assertTrue(form.is_valid())

    def test_invalid_zip_is_rejected(self):
        ff_file = SimpleUploadedFile('ff.zip', b'not a zip file')
        form = ForcefieldForm(data=self._base_data(), files={'ff_file': ff_file})
        self.assertFalse(form.is_valid())
        self.assertIn('ff_file', form.errors)

    def test_empty_zip_is_rejected(self):
        ff_file = SimpleUploadedFile('ff.zip', make_zip_bytes(names=()))
        form = ForcefieldForm(data=self._base_data(), files={'ff_file': ff_file})
        self.assertFalse(form.is_valid())
        self.assertIn('ff_file', form.errors)

    def test_namd_software_is_rejected(self):
        data = self._base_data()
        data['software'] = [self.namd.pk]
        ff_file = SimpleUploadedFile('ff.zip', make_zip_bytes())
        form = ForcefieldForm(data=data, files={'ff_file': ff_file})
        self.assertFalse(form.is_valid())
        self.assertIn('software', form.errors)

    def test_duplicate_name_for_same_software_is_rejected(self):
        existing = Forcefield(name='martini 2.0', curator=self.user)
        existing.save()
        existing.software.add(self.gromacs)
        ff_file = SimpleUploadedFile('ff.zip', make_zip_bytes())
        form = ForcefieldForm(data=self._base_data(), files={'ff_file': ff_file})
        self.assertFalse(form.is_valid())
        self.assertIn('name', form.errors)

    def test_missing_software_raises_typeerror(self):
        """clean() unconditionally does `cleaned_data.get('software')[0]`. When the software field itself
        fails validation (e.g. missing/empty), Django's cleaned_data simply omits the key, so `.get()`
        returns None and `[0]` raises TypeError instead of the form gracefully surfacing "this field is
        required" like it does for every other missing field.
        """
        form = ForcefieldForm(data={})
        with self.assertRaises(TypeError):
            form.is_valid()


class FfCommentFormTest(TestCase):

    def test_form_is_valid(self):
        form = FfCommentForm(data={'comment': 'Great forcefield!'})
        self.assertTrue(form.is_valid())

    def test_blank_comment_is_valid(self):
        form = FfCommentForm(data={'comment': ''})
        self.assertTrue(form.is_valid())


class AdminFormsTest(TestCase):

    def test_forcefield_admin_form_missing_data_is_invalid(self):
        form = ForcefieldAdminForm(data={})
        self.assertFalse(form.is_valid())

    def test_ff_comment_admin_form_missing_data_is_invalid(self):
        form = FfCommentAdminForm(data={})
        self.assertFalse(form.is_valid())
