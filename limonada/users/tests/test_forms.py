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

# Django
from django.contrib.auth.models import User
from django.test import TestCase

# local Django
from users.forms import LoginForm, SignUpForm, UpdateForm


class SignUpFormTest(TestCase):

    def _base_data(self):
        return {
            'username': 'john', 'first_name': 'John', 'last_name': 'Lennon', 'email': 'lennon@thebeatles.com',
            'password1': 'a-very-unlikely-pw123', 'password2': 'a-very-unlikely-pw123', 'utype': 'AC',
            'institution': 'Univ. Reims', 'position': 'Researcher', 'address': '', 'miscellaneous': '',
        }

    def test_valid_data(self):
        form = SignUpForm(data=self._base_data())
        self.assertTrue(form.is_valid())

    def test_mismatched_passwords_is_invalid(self):
        data = self._base_data()
        data['password2'] = 'something-else'
        form = SignUpForm(data=data)
        self.assertFalse(form.is_valid())

    def test_duplicate_email_is_invalid(self):
        User.objects.create_user('paul', 'lennon@thebeatles.com', 'paulpassword')
        form = SignUpForm(data=self._base_data())
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_missing_required_fields_is_invalid(self):
        form = SignUpForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['username', 'password1', 'password2', 'email', 'utype', 'institution', 'position']:
            self.assertIn(field, form.errors)


class UpdateFormTest(TestCase):
    """UpdateForm.Meta.fields lists Profile fields (utype, institution, ...) that don't exist on User, the
    form's Meta.model. This is valid because each is also declared explicitly on the form class itself, so
    ModelForm never tries to auto-generate them from the model. The view never calls form.save() -- it
    copies cleaned_data onto request.user/request.user.profile manually -- so this never triggers a save
    against a nonexistent User field.
    """

    def test_valid_data(self):
        form = UpdateForm(data={
            'first_name': 'John', 'last_name': 'Lennon', 'email': 'lennon@thebeatles.com', 'utype': 'AC',
            'institution': 'Univ. Reims', 'position': 'Researcher', 'address': '', 'miscellaneous': '',
        })
        self.assertTrue(form.is_valid())

    def test_missing_required_fields_is_invalid(self):
        'email is inherited from the built-in User.email field, which is blank=True -- not required here'
        form = UpdateForm(data={})
        self.assertFalse(form.is_valid())
        for field in ['utype', 'institution', 'position']:
            self.assertIn(field, form.errors)
        self.assertNotIn('email', form.errors)


class LoginFormTest(TestCase):

    def test_missing_fields_is_invalid(self):
        form = LoginForm(data={})
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)
        self.assertIn('password', form.errors)
